"""Ask the vision model for the next controller action, given a screenshot.

The agent loop (agent.py) calls Decider.decide() once per step with the
latest capture (capture.py), the goal and the last few steps. The model is
Gemini 4 Hydrogen through google-genai (decisions 2026-11-30, vision model;
it was Gemini 3.8 Flash until S1.8.2),
asked for JSON: a screen type, a reason, one controller Action (F1.3) and,
when it has one, a short note worth remembering ("Y = inspect"). The Decider
keeps the last MAX_NOTES distinct notes and sends them with every prompt.
While playing, the model also names the objective it's heading for (target);
the Decider keeps it, ignoring any other target named meanwhile, and sends
it back until a reply marks it reached or abandoned (S1.7.3). When the agent
loop finds its last moves barely changed the screen, the prompt says it seems
stuck and lists them (S1.7.4).
Anything unusable becomes SAFE_DEFAULT, a 1 s wait, with the problem logged;
3 failed calls in a row raise AgentError, and so does the run's 4th call that
the model answers 503 UNAVAILABLE (counted for the whole run, through the
agent's Budget), both naming the model. Each call's cost comes from its
token usage at the model's price. Design: docs/design/F1.4.md.

Built for S1.4.2; the "play" prompt and the notes for S1.4.6; the game's
hint for S1.7.1, the kept target for S1.7.3, the stuck notice for S1.7.4 and
walking around obstacles for S1.7.6 (docs/design/F1.7.md); Gemini 4 Hydrogen and
continuing the saved game for S1.8.2; one retry of a timed-out call for S1.9.1; the
"move" action in the play instructions for S1.10.1, and move plans ("then") for S1.10.2
(docs/design/F1.10.md); the reply's text on each Decision for S5.3.2; stopping on the
run's 4th 503 and naming the model in AgentError for S1.9.2.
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
    MAX_DURATION_S,
    OPTIONAL_KIND_FIELDS,
    STICKS,
    TAP_S,
    Action,
    ActionError,
    check_action,
)

MODEL = "gemini-4-hydrogen"  # chosen in S1.8.1 (decisions 2026-11-30, vision model)
# Gemini 4 Hydrogen's prices (flat, checked 2026-11-30; the same as 3.8 Flash's from 2027).
PRICE_PER_M_INPUT_USD = 1.50
PRICE_PER_M_OUTPUT_USD = 7.50  # output includes thinking tokens
API_KEY_VARIABLE = "GEMINI_API_KEY"
TIMEOUT_S = 30
MAX_OUTPUT_TOKENS = 1024
JPEG_QUALITY = 80
RECENT_STEPS = 5
MAX_THEN = 2  # a plan is at most 3 actions: the reply's action and 2 more (S1.10.2)
MAX_PLAN_S = MAX_DURATION_S  # a plan's actions together last at most 10 s (S1.10.2)
MAX_NOTES = 10  # S1.4.6 AC2: the newest are kept
MAX_UNAVAILABLE = 4  # the run's 4th 503 stops it (S1.9.2, owner 2026-12-07)
MAX_REPLY_CHARS = 4000  # the reply kept for the run log and the live feed (S5.3.2)
NOTE_MAX_CHARS = 200  # guessed: a note is a line, not an essay; keeps the prompt small
TARGET_MAX_CHARS = 200  # S1.7.3 AC3: a target names one thing on screen
TARGET_ENDS = {"reached", "abandoned"}  # the target_status values that end a target
FAILURES_FOR_AGENT_ERROR = 3

SCREEN_TYPES = {"menu", "loading", "cutscene", "gameplay", "other"}
GOALS = {"reach gameplay", "play"}
SAFE_DEFAULT = Action(kind="wait", duration_s=1)
ACTION_FIELDS = {"kind", "button", "stick", "direction", "duration_s", "button_hold_s"}

log = logging.getLogger(__name__)

# A whole "move" for the instructions: in the S1.10.4 replay the model left out button and
# duration_s in 8 of 9 replies when only the field names were listed.
MOVE_EXAMPLE = json.dumps(
    {"kind": "move", "stick": "left", "direction": "left", "duration_s": 0.8, "button": "a",
     "button_hold_s": 0.5}
)  # fmt: skip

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
  through intros and dialogue. On a title or main menu, pick Continue, Resume
  or Load (the latest save): start a new game only when there's none of those.
- "play": play like a player following the game's lead.
  Look first for objective markers, waypoints and button prompts on screen,
  and head for them.
  When an on-screen prompt shows a button, press the button the prompt shows.
  With none in sight, keep moving, look around with the camera, follow
  paths, and use interact or attack buttons now and then. Never open the
  pause menu, never quit, and don't press start or back.
  Name the objective you're heading for as target, in a few words (for
  example "white circle on the kitchen counter"). It's sent back to you as
  your current target. Keep it until it's reached or abandoned: set
  target_status to "reached" when you get there, or "abandoned" if you
  can't; a new target counts only after that.
  If something blocks the straight line to your target (a counter,
  furniture, a wall), don't push into it: walk around it along the open
  floor, on the side with the clearer path, then head for the target again.
  While playing you may also use move: push a stick and press a button at
  the same moment, to jump while moving or attack while moving. A move
  always needs stick, direction, duration_s and button (the button to
  press, such as the jump button), and may add button_hold_s: how long to
  hold that button (at most duration_s; a longer hold often means a higher
  jump). Without button_hold_s the button is tapped. A whole move, jumping
  left with a held jump button:
  {MOVE_EXAMPLE}
  While playing you may also give then: up to 2 more actions, done straight
  after action with no new look at the screen, for things that must happen
  in quick succession (jump, then steer in the air; jump, then attack). A
  plan lasts at most 10 s; keep it short, and use single actions for plain
  walking.
"""

FIELD_SCHEMAS = {
    "button": {"type": "string", "enum": sorted(BUTTONS)},
    "stick": {"type": "string", "enum": sorted(STICKS)},
    "direction": {"type": "string", "enum": sorted(DIRECTIONS)},
    "duration_s": {"type": "number"},
    "button_hold_s": {"type": "number"},
}


def kind_schema(kind: str) -> dict:
    """One kind of action as a JSON schema: exactly its fields, the needed ones required."""
    fields = sorted(KIND_FIELDS[kind] | OPTIONAL_KIND_FIELDS.get(kind, set()))
    return {
        "type": "object",
        "properties": {
            "kind": {"type": "string", "enum": [kind]},
            **{field: FIELD_SCHEMAS[field] for field in fields},
        },
        "required": ["kind", *sorted(KIND_FIELDS[kind])],
    }


# One shape per kind, so the model can't leave out a field its kind needs: in the S1.10.4
# replay, with only "kind" required, it sent a move without its button in 8 of 9 replies.
ACTION_SCHEMA = {"anyOf": [kind_schema(kind) for kind in sorted(KIND_FIELDS)]}
REPLY_SCHEMA = {
    "type": "object",
    "properties": {
        "screen_type": {"type": "string", "enum": sorted(SCREEN_TYPES)},
        "reason": {"type": "string"},
        "note": {"type": "string"},
        "target": {"type": "string"},
        "target_status": {"type": "string", "enum": sorted(TARGET_ENDS)},
        "action": ACTION_SCHEMA,
        "then": {"type": "array", "items": ACTION_SCHEMA},  # a move plan (S1.10.2)
    },
    "required": ["screen_type", "reason", "action"],
}


class AgentError(Exception):
    """The model can't be reached: FAILURES_FOR_AGENT_ERROR calls failed in a row, or
    the run's MAX_UNAVAILABLE-th call answered 503 UNAVAILABLE (S1.9.2)."""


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
    then: tuple[Action, ...] = ()  # the plan's actions after action (S1.10.2)


@dataclass(frozen=True)
class Decision:
    """The next action. problem says why SAFE_DEFAULT was used, if it was."""

    action: Action
    reason: str
    screen_type: str
    cost_usd: float
    problem: str | None = None
    note: str | None = None  # something the model wants to remember (S1.4.6)
    target: str | None = None  # the target sent with this step's prompt (S1.7.3)
    retried: str | None = None  # the timeout that made this step ask again (S1.9.1)
    then: tuple[Action, ...] = ()  # the plan's actions after action (S1.10.2)
    dropped: str | None = None  # why some of the reply's then actions were dropped (S1.10.2)
    reply: str | None = None  # the reply's text as received, cut to MAX_REPLY_CHARS (S5.3.2)


ModelCall = Callable[[bytes, str], ModelReply]


class Decider:
    """Asks the model for each step's action and counts failed calls in a row.

    call_model(jpeg_bytes, prompt) makes the call; the default calls Gemini.
    Tests pass a fake one.
    """

    def __init__(self, call_model: ModelCall | None = None):
        self._call_model = call_model
        self._failures_in_a_row = 0
        self._unavailable = 0  # 503s, when the caller doesn't count them for the run
        self.notes: list[str] = []  # oldest first, at most MAX_NOTES, no repeats
        self.target: str | None = None  # what the agent is heading for while playing

    def _count_unavailable(self) -> int:
        self._unavailable += 1
        return self._unavailable

    def decide(
        self,
        screenshot: Image.Image,
        goal: str,
        recent: list[Step],
        hint: str | None = None,
        stuck: list[Action] | None = None,
        may_retry: Callable[[], bool] | None = None,
        count_unavailable: Callable[[], int] | None = None,
    ) -> Decision:
        """The next action for screenshot. Raises AgentError on the 3rd failed step in a row.

        A call the model answers 503 UNAVAILABLE is counted with count_unavailable,
        which returns the run's total so far (the agent passes Budget.count_unavailable;
        without it the Decider counts its own). The MAX_UNAVAILABLE-th raises
        AgentError naming the model (S1.9.2).

        hint is the game's play_hint, sent only with the "play" goal (S1.7.1).
        The kept target is sent and updated only with the "play" goal (S1.7.3).
        stuck, the moves that barely changed the screen, adds the stuck notice
        with the "play" goal (S1.7.4). A call that times out is made once more,
        unless may_retry says no more calls may be made (the cost cap, S1.9.1);
        the Decision's retried then says why.
        """
        if self._call_model is None:
            self._call_model = gemini_caller()
        target = self.target if goal == "play" else None
        retried: str | None = None
        try:
            prompt = prompt_for(goal, recent, self.notes, hint, target, stuck)
            image = jpeg_bytes(screenshot)
            try:
                reply = self._call_model(image, prompt)
            except Exception as first:
                if not is_timeout(first) or (may_retry is not None and not may_retry()):
                    raise
                retried = str(first)
                log.warning("model call timed out (%s): retrying once", first)
                reply = self._call_model(image, prompt)
        except Exception as error:  # any failure, the SDK's timeout included
            self._failures_in_a_row += 1
            problem = f"model call failed: {error}"
            if retried:
                problem = f"model call failed: {retried}; retried once: {error}"
            log.warning(problem)
            if is_unavailable(error):
                count = count_unavailable or self._count_unavailable
                total = count()
                if total >= MAX_UNAVAILABLE:
                    raise AgentError(
                        f"{MODEL} is unavailable: {total} calls answered 503 UNAVAILABLE; "
                        f"last: {error}"
                    ) from error
            if self._failures_in_a_row >= FAILURES_FOR_AGENT_ERROR:
                raise AgentError(
                    f"{FAILURES_FOR_AGENT_ERROR} model calls failed in a row ({MODEL}); "
                    f"last: {error}"
                ) from error
            return Decision(SAFE_DEFAULT, "", "other", 0.0, problem, target=target, retried=retried)

        self._failures_in_a_row = 0
        cost = cost_usd(reply)
        text = reply.text[:MAX_REPLY_CHARS]
        try:
            action, reason, screen_type, note = parse_reply(reply.text)
        except ValueError as error:
            problem = f"unusable reply: {error}"
            log.warning(problem)
            return Decision(
                SAFE_DEFAULT, "", "other", cost, problem,
                target=target, retried=retried, reply=text,
            )  # fmt: skip
        if note:
            self.remember(note)
        if goal != "play":
            # Plans and combined actions are only for playing (S1.10.2 AC5).
            dropped = "then dropped: plans are only while playing" if "then" in reply.text else None
            if action.kind == "move":
                problem = "refused move: combined actions are only while playing"
                log.warning(problem)
                return Decision(
                    SAFE_DEFAULT, "", screen_type, cost, problem,
                    target=target, retried=retried, dropped=dropped, reply=text,
                )  # fmt: skip
            return Decision(
                action, reason, screen_type, cost,
                note=note, target=target, retried=retried, dropped=dropped, reply=text,
            )  # fmt: skip
        self.keep_target(*parse_target(reply.text))
        then, dropped = parse_plan(reply.text, action)
        if dropped:
            log.warning("plan: %s", dropped)
        return Decision(
            action, reason, screen_type, cost,
            note=note, target=target, retried=retried, then=then, dropped=dropped, reply=text,
        )  # fmt: skip

    def remember(self, note: str) -> None:
        """Keep note as the newest; a repeat moves to the newest place; at most MAX_NOTES."""
        if note in self.notes:
            self.notes.remove(note)
        self.notes.append(note)
        del self.notes[:-MAX_NOTES]

    def keep_target(self, target: str | None, status: str | None) -> None:
        """A status ends the kept target (a target in the same reply is ignored). A named
        target is kept only when there's none: until the current one is ended, a new or
        reworded one is ignored, so the agent sticks to one objective (S1.7.3 AC6)."""
        if status:
            self.target = None
        elif target and self.target is None:
            self.target = target


def prompt_for(
    goal: str,
    recent: list[Step],
    notes: list[str] | None = None,
    hint: str | None = None,
    target: str | None = None,
    stuck: list[Action] | None = None,
) -> str:
    """The text sent with each screenshot: the goal, the game's hint and the stuck notice (play
    only), the current target, the notes so far and the last steps."""
    lines = [f'Goal: "{goal}".']
    if hint and goal == "play":
        lines.append(f"Hint for this game: {hint}")
    if target:
        lines.append(f"Current target: {target}")
    if stuck and goal == "play":
        moves = "; ".join(describe(action) for action in stuck)
        lines.append(
            f"You seem stuck: your last {len(stuck)} actions barely changed the screen: {moves}. "
            "Try something different (another direction, the camera, another button), "
            'or set target_status to "abandoned".'
        )
    if notes:
        lines.append("Notes you made so far, oldest first:")
        lines.extend(f"- {note}" for note in notes)
    shown = recent[-RECENT_STEPS:]
    if shown:
        lines.append("Your last steps, oldest first:")
        for step in shown:
            fields = {k: v for k, v in vars(step.action).items() if v is not None}
            then = "".join(f"; then: {describe(extra)}" for extra in step.then)
            lines.append(
                f"- screen: {step.screen_type}; action: {fields}{then}; reason: {step.reason}"
            )
    lines.append("Choose the next action for this screenshot.")
    return "\n".join(lines)


def describe(action: Action) -> str:
    """An action in a few words: "press a", "left stick right", "left stick right + a", "wait"."""
    if action.kind == "stick":
        return f"{action.stick} stick {action.direction}"
    if action.kind == "move":
        held = f" held {action.button_hold_s:g} s" if action.button_hold_s else ""
        return f"{action.stick} stick {action.direction} + {action.button}{held}"
    if action.kind in ("press", "hold"):
        return f"{action.kind} {action.button}"
    return action.kind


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


def action_seconds(action: Action) -> float:
    """How long an action takes: a press is a TAP_S tap, the others their duration_s."""
    return TAP_S if action.kind == "press" else action.duration_s


def parse_plan(text: str, first: Action) -> tuple[tuple[Action, ...], str | None]:
    """(then, dropped) from a reply parse_reply already accepted, whose action is first.

    then is up to MAX_THEN good actions from the reply's "then", in order;
    a bad one is dropped, as is any past MAX_THEN, and any that would take
    the plan (first included) past MAX_PLAN_S, with the rest. dropped says
    what was dropped and why, or is None (S1.10.2).
    """
    raw = json.loads(text).get("then")
    if raw is None:
        return (), None
    if not isinstance(raw, list):
        return (), f"then isn't a list: {raw!r}"[:120]
    kept: list[Action] = []
    problems: list[str] = []
    seconds = action_seconds(first)
    for index, fields in enumerate(raw):
        where = f"then[{index}]"
        if len(kept) == MAX_THEN:
            problems.append(f"{where}: a plan is at most {MAX_THEN + 1} actions")
            continue
        try:
            if not isinstance(fields, dict):
                raise ActionError(f"not an action: {fields!r}")
            unknown = set(fields) - ACTION_FIELDS
            if unknown:
                raise ActionError(f"unknown field {sorted(unknown)[0]!r}")
            action = Action(**fields)
            check_action(action)
        except ActionError as error:
            problems.append(f"{where}: {error}")
            continue
        if seconds + action_seconds(action) > MAX_PLAN_S:
            problems.append(f"{where}: the plan would pass {MAX_PLAN_S:g} s; the rest dropped")
            break
        kept.append(action)
        seconds += action_seconds(action)
    return tuple(kept), "; ".join(problems) or None


def parse_target(text: str) -> tuple[str | None, str | None]:
    """(target, target_status) from a reply parse_reply already accepted.

    Never makes a reply unusable: a blank or non-text target is None, a long
    one is cut to TARGET_MAX_CHARS, and a status other than "reached" or
    "abandoned" is None.
    """
    data = json.loads(text)
    target = data.get("target")
    target = (
        target.strip()[:TARGET_MAX_CHARS] if isinstance(target, str) and target.strip() else None
    )
    status = data.get("target_status")
    return target, status if status in TARGET_ENDS else None


def cost_usd(reply: ModelReply) -> float:
    """What a call cost, from its token usage at the model's price."""
    return (
        reply.input_tokens * PRICE_PER_M_INPUT_USD + reply.output_tokens * PRICE_PER_M_OUTPUT_USD
    ) / 1_000_000


def is_unavailable(error: Exception) -> bool:
    """True if the model answered 503 UNAVAILABLE ("high demand", S1.9.2): the SDK's
    ServerError has code 503, and its text starts "503 UNAVAILABLE"."""
    return getattr(error, "code", None) == 503 or "503 UNAVAILABLE" in str(error)


def is_timeout(error: Exception) -> bool:
    """True if a model call failed by taking too long: the server's 504 DEADLINE_EXCEEDED,
    Python's TimeoutError, or the SDK's "timed out" (S1.9.1)."""
    text = str(error)
    return isinstance(error, TimeoutError) or "DEADLINE_EXCEEDED" in text or "timed out" in text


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
