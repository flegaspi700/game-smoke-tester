"""Ask the vision model for the next controller action, given a screenshot.

The agent loop (agent.py) calls Decider.decide() once per step with the
latest capture (capture.py), the goal and the last few steps. The model is
Gemini 3.8 Flash through google-genai (decisions 2026-11-24, vision model),
asked for JSON: a screen type, a reason, one controller Action (F1.3) and,
when it has one, a short note worth remembering ("Y = inspect"). The Decider
keeps the last MAX_NOTES distinct notes and sends them with every prompt.
Anything unusable becomes SAFE_DEFAULT, a 1 s wait, with the problem logged;
3 failed calls in a row raise AgentError. Each call's cost comes from its
token usage at the model's price. Design: docs/design/F1.4.md.

Built for S1.4.2; the "play" prompt and the notes for S1.4.6; the game's
hint for S1.7.1 (docs/design/F1.7.md).
"""

import io
import json
import logging
import os
from collections.abc import Callable
from dataclasses import dataclass

from PIL import Image

from game_smoke_tester.controller import (
    BUTTONS,
    DIRECTIONS,
    KIND_FIELDS,
    STICKS,
    Action,
    ActionError,
    check_action,
)

MODEL = "gemini-3.8-flash"
# The January 2027 prices, so the cost cap never underestimates (decisions 2026-11-24).
PRICE_PER_M_INPUT_USD = 1.50
PRICE_PER_M_OUTPUT_USD = 7.50  # output includes thinking tokens
API_KEY_VARIABLE = "GEMINI_API_KEY"
TIMEOUT_S = 30
MAX_OUTPUT_TOKENS = 1024
JPEG_QUALITY = 80
RECENT_STEPS = 5
MAX_NOTES = 10  # S1.4.6 AC2: the newest are kept
NOTE_MAX_CHARS = 200  # guessed: a note is a line, not an essay; keeps the prompt small
FAILURES_FOR_AGENT_ERROR = 3

SCREEN_TYPES = {"menu", "loading", "cutscene", "gameplay", "other"}
GOALS = {"reach gameplay", "play"}
SAFE_DEFAULT = Action(kind="wait", duration_s=1)
ACTION_FIELDS = {"kind", "button", "stick", "direction", "duration_s"}

log = logging.getLogger(__name__)

SYSTEM_INSTRUCTION = f"""\
You are testing a PC game with an Xbox controller. Each turn you see one
screenshot of the game window and choose ONE controller action.

Actions (each kind takes exactly these fields):
- press: tap a button. Fields: kind, button.
- hold: hold a button. Fields: kind, button, duration_s.
- stick: push a stick fully in a direction. Fields: kind, stick, direction, duration_s.
- wait: do nothing. Fields: kind, duration_s.
Buttons: {", ".join(sorted(BUTTONS))}.
Sticks: {", ".join(sorted(STICKS))} (left usually moves, right usually turns the camera).
Directions: {", ".join(sorted(DIRECTIONS))}.
duration_s is above 0 and at most 10.

Also say what kind of screen this is (one of {", ".join(sorted(SCREEN_TYPES))}),
and give a short reason for your action. If you learn something worth
remembering for later steps (what a button does here, how to close a popup),
add it as a short note, for example "Y = inspect". Your notes so far are sent
with each step.

Goals:
- "reach gameplay": get from the title screen through the menus into the game
  itself, where you control the character. Accept defaults, skip or continue
  through intros and dialogue, start a new game.
- "play": play like a player following the game's lead.
  Look first for objective markers, waypoints and button prompts on screen,
  and head for them.
  When an on-screen prompt shows a button, press the button the prompt shows.
  With none in sight, keep moving, look around with the camera, follow
  paths, and use interact or attack buttons now and then. Never open the
  pause menu, never quit, and don't press start or back.
"""

REPLY_SCHEMA = {
    "type": "object",
    "properties": {
        "screen_type": {"type": "string", "enum": sorted(SCREEN_TYPES)},
        "reason": {"type": "string"},
        "note": {"type": "string"},
        "action": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": sorted(KIND_FIELDS)},
                "button": {"type": "string", "enum": sorted(BUTTONS)},
                "stick": {"type": "string", "enum": sorted(STICKS)},
                "direction": {"type": "string", "enum": sorted(DIRECTIONS)},
                "duration_s": {"type": "number"},
            },
            "required": ["kind"],
        },
    },
    "required": ["screen_type", "reason", "action"],
}


class AgentError(Exception):
    """The model can't be reached: FAILURES_FOR_AGENT_ERROR calls failed in a row."""


@dataclass(frozen=True)
class ModelReply:
    """What one model call returned: its text and token usage (output includes thinking)."""

    text: str
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class Step:
    """An earlier step, as the model is reminded of it."""

    screen_type: str
    action: Action
    reason: str


@dataclass(frozen=True)
class Decision:
    """The next action. problem says why SAFE_DEFAULT was used, if it was."""

    action: Action
    reason: str
    screen_type: str
    cost_usd: float
    problem: str | None = None
    note: str | None = None  # something the model wants to remember (S1.4.6)


ModelCall = Callable[[bytes, str], ModelReply]


class Decider:
    """Asks the model for each step's action and counts failed calls in a row.

    call_model(jpeg_bytes, prompt) makes the call; the default calls Gemini.
    Tests pass a fake one.
    """

    def __init__(self, call_model: ModelCall | None = None):
        self._call_model = call_model
        self._failures_in_a_row = 0
        self.notes: list[str] = []  # oldest first, at most MAX_NOTES, no repeats

    def decide(
        self, screenshot: Image.Image, goal: str, recent: list[Step], hint: str | None = None
    ) -> Decision:
        """The next action for screenshot. Raises AgentError on the 3rd failed call in a row.

        hint is the game's play_hint, sent only with the "play" goal (S1.7.1).
        """
        if self._call_model is None:
            self._call_model = gemini_caller()
        try:
            prompt = prompt_for(goal, recent, self.notes, hint)
            reply = self._call_model(jpeg_bytes(screenshot), prompt)
        except Exception as error:  # any failure, the SDK's timeout included
            self._failures_in_a_row += 1
            problem = f"model call failed: {error}"
            log.warning(problem)
            if self._failures_in_a_row >= FAILURES_FOR_AGENT_ERROR:
                raise AgentError(
                    f"{FAILURES_FOR_AGENT_ERROR} model calls failed in a row; last: {error}"
                ) from error
            return Decision(SAFE_DEFAULT, "", "other", 0.0, problem)

        self._failures_in_a_row = 0
        cost = cost_usd(reply)
        try:
            action, reason, screen_type, note = parse_reply(reply.text)
        except ValueError as error:
            problem = f"unusable reply: {error}"
            log.warning(problem)
            return Decision(SAFE_DEFAULT, "", "other", cost, problem)
        if note:
            self.remember(note)
        return Decision(action, reason, screen_type, cost, note=note)

    def remember(self, note: str) -> None:
        """Keep note as the newest; a repeat moves to the newest place; at most MAX_NOTES."""
        if note in self.notes:
            self.notes.remove(note)
        self.notes.append(note)
        del self.notes[:-MAX_NOTES]


def prompt_for(
    goal: str, recent: list[Step], notes: list[str] | None = None, hint: str | None = None
) -> str:
    """The text sent with each screenshot: the goal, the game's hint (play only), the notes so
    far and the last steps."""
    lines = [f'Goal: "{goal}".']
    if hint and goal == "play":
        lines.append(f"Hint for this game: {hint}")
    if notes:
        lines.append("Notes you made so far, oldest first:")
        lines.extend(f"- {note}" for note in notes)
    shown = recent[-RECENT_STEPS:]
    if shown:
        lines.append("Your last steps, oldest first:")
        for step in shown:
            fields = {k: v for k, v in vars(step.action).items() if v is not None}
            lines.append(f"- screen: {step.screen_type}; action: {fields}; reason: {step.reason}")
    lines.append("Choose the next action for this screenshot.")
    return "\n".join(lines)


def parse_reply(text: str) -> tuple[Action, str, str, str | None]:
    """(action, reason, screen_type, note) from the model's JSON.

    note is None if there's none, or it's blank or not text: a bad note never
    makes a reply unusable. A long note is cut to NOTE_MAX_CHARS. Raises
    ValueError saying what's wrong with the rest.
    """
    if not text.strip():
        raise ValueError("empty reply")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        raise ValueError(f"reply isn't JSON: {text[:80]!r}") from None
    if not isinstance(data, dict):
        raise ValueError("reply isn't a JSON object")

    screen_type = data.get("screen_type")
    if screen_type not in SCREEN_TYPES:
        raise ValueError(f"bad or missing screen_type {screen_type!r}")
    reason = data.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("missing reason")
    fields = data.get("action")
    if not isinstance(fields, dict):
        raise ValueError(f"bad or missing action {fields!r}")
    unknown = set(fields) - ACTION_FIELDS
    if unknown:
        raise ValueError(f"unknown field {sorted(unknown)[0]!r} in action")
    action = Action(**fields)
    try:
        check_action(action)
    except ActionError as error:
        raise ValueError(str(error)) from None
    note = data.get("note")
    note = note.strip()[:NOTE_MAX_CHARS] if isinstance(note, str) and note.strip() else None
    return action, reason, screen_type, note


def cost_usd(reply: ModelReply) -> float:
    """What a call cost, from its token usage at the model's price."""
    return (
        reply.input_tokens * PRICE_PER_M_INPUT_USD + reply.output_tokens * PRICE_PER_M_OUTPUT_USD
    ) / 1_000_000


def jpeg_bytes(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, format="JPEG", quality=JPEG_QUALITY)
    return buffer.getvalue()


def gemini_caller() -> ModelCall:
    """A call_model that asks Gemini, with one client reused for every call.

    The key is passed explicitly: the SDK would otherwise prefer GOOGLE_API_KEY
    if some other tool had set it.
    """
    from google import genai
    from google.genai import types

    api_key = os.environ.get(API_KEY_VARIABLE)
    if not api_key:
        raise RuntimeError(f"{API_KEY_VARIABLE} isn't set")
    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=TIMEOUT_S * 1000))
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_INSTRUCTION,
        response_mime_type="application/json",
        response_json_schema=REPLY_SCHEMA,
        max_output_tokens=MAX_OUTPUT_TOKENS,
        thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW),
    )

    def call(image: bytes, prompt: str) -> ModelReply:
        response = client.models.generate_content(
            model=MODEL,
            contents=[types.Part.from_bytes(data=image, mime_type="image/jpeg"), prompt],
            config=config,
        )
        usage = response.usage_metadata
        output = (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
        return ModelReply(response.text or "", usage.prompt_token_count or 0, output)

    return call
