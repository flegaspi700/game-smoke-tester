"""Tests for game_smoke_tester.vision: asking the model for the next action (S1.4.2).

Unit tests pass a fake call_model, so they cost nothing and need no key.
The one real-model test is marked costs_money: the normal test command
leaves it out; run it with `uv run --env-file .env pytest -m costs_money`.
"""

import json
import logging
from pathlib import Path

import pytest
from PIL import Image

from game_smoke_tester.controller import Action
from game_smoke_tester.vision import (
    SAFE_DEFAULT,
    SCREEN_TYPES,
    AgentError,
    Decider,
    ModelReply,
    Step,
    cost_usd,
)

SCREENSHOT = Image.new("RGB", (64, 36), (30, 60, 90))
TITLE_SCREEN = Path(__file__).parent / "data" / "local" / "title_screen.jpg"


class FakeModel:
    """Returns replies in turn (an Exception is raised instead); records what it was sent."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls: list[tuple[bytes, str]] = []

    def __call__(self, image: bytes, prompt: str) -> ModelReply:
        self.calls.append((image, prompt))
        reply = self.replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        return reply


def reply(payload, input_tokens=2000, output_tokens=100) -> ModelReply:
    text = payload if isinstance(payload, str) else json.dumps(payload)
    return ModelReply(text=text, input_tokens=input_tokens, output_tokens=output_tokens)


GOOD = {
    "screen_type": "menu",
    "reason": "Title screen says press any button",
    "action": {"kind": "press", "button": "a"},
}


# --- S1.4.2 AC1: a well-formed reply gives an action, a reason and a screen type ---


@pytest.mark.parametrize("goal", ["reach gameplay", "play"])
def test_good_reply_gives_action_reason_and_screen_type(goal):
    """S1.4.2 AC1"""
    model = FakeModel(reply(GOOD))
    recent = [Step("loading", Action(kind="wait", duration_s=2), "Still loading")]

    decision = Decider(call_model=model).decide(SCREENSHOT, goal, recent)

    assert decision.action == Action(kind="press", button="a")
    assert decision.reason == "Title screen says press any button"
    assert decision.screen_type == "menu"
    assert decision.problem is None
    image, prompt = model.calls[0]
    assert image[:2] == b"\xff\xd8"  # sent as a JPEG
    assert goal in prompt and "Still loading" in prompt


def test_stick_action_with_all_its_fields_is_parsed():
    """S1.4.2 AC1 (a stick push)"""
    payload = {
        "screen_type": "gameplay",
        "reason": "Path ahead",
        "action": {"kind": "stick", "stick": "left", "direction": "up_left", "duration_s": 1.5},
    }
    decision = Decider(call_model=FakeModel(reply(payload))).decide(SCREENSHOT, "play", [])

    assert decision.action == Action(
        kind="stick", stick="left", direction="up_left", duration_s=1.5
    )


def test_only_the_last_5_steps_are_sent():
    """S1.4.2 AC1 (the last few actions; edge: a long history)"""
    model = FakeModel(reply(GOOD))
    recent = [Step("menu", Action(kind="press", button="a"), f"step {n}") for n in range(12)]

    Decider(call_model=model).decide(SCREENSHOT, "reach gameplay", recent)

    prompt = model.calls[0][1]
    assert "step 11" in prompt and "step 7" in prompt and "step 6" not in prompt


def test_no_recent_steps_is_fine():
    """S1.4.2 AC1 (edge: the first step has no history)"""
    decision = Decider(call_model=FakeModel(reply(GOOD))).decide(SCREENSHOT, "reach gameplay", [])

    assert decision.action == Action(kind="press", button="a")


def test_cost_comes_from_token_usage_at_the_model_price():
    """S1.4.2 AC1 (cost per call, used by the cost cap S1.4.4)"""
    assert cost_usd(ModelReply("", input_tokens=2000, output_tokens=100)) == pytest.approx(0.00375)
    decision = Decider(call_model=FakeModel(reply(GOOD, 2000, 100))).decide(SCREENSHOT, "play", [])
    assert decision.cost_usd == pytest.approx(0.00375)


def test_screen_types_are_the_five_named():
    """S1.4.2 AC1"""
    assert {"menu", "loading", "cutscene", "gameplay", "other"} == SCREEN_TYPES


# --- S1.4.2 AC2: an unusable reply gives the safe default, and the problem is logged ---


@pytest.mark.parametrize(
    ("payload", "problem"),
    [
        ("", "empty reply"),
        ("I think you should press A", "isn't JSON"),
        ("[1, 2]", "isn't a JSON object"),
        ({"reason": "x", "action": {"kind": "press", "button": "a"}}, "screen_type"),
        ({"screen_type": "menu", "action": {"kind": "press", "button": "a"}}, "reason"),
        ({"screen_type": "menu", "reason": "x"}, "action"),
        ({**GOOD, "screen_type": "boss fight"}, "screen_type"),
        ({**GOOD, "action": "press a"}, "action"),
        ({**GOOD, "action": {"kind": "press", "button": "guide"}}, "unknown button 'guide'"),
        ({**GOOD, "action": {"kind": "jump"}}, "unknown kind 'jump'"),
        ({**GOOD, "action": {"kind": "hold", "button": "a", "duration_s": 60}}, "duration_s"),
        ({**GOOD, "action": {"kind": "press", "button": "a", "force": 9}}, "unknown field 'force'"),
    ],
)
def test_unusable_reply_gives_the_safe_default_and_logs_the_problem(payload, problem, caplog):
    """S1.4.2 AC2"""
    with caplog.at_level(logging.WARNING, logger="game_smoke_tester.vision"):
        decision = Decider(call_model=FakeModel(reply(payload))).decide(SCREENSHOT, "play", [])

    assert decision.action == SAFE_DEFAULT == Action(kind="wait", duration_s=1)
    assert problem in decision.problem
    assert problem in caplog.text
    assert decision.cost_usd > 0  # the call happened, so it still costs


# --- S1.4.2 AC3: a failed or slow call gives the safe default; 3 in a row is an agent error ---


@pytest.mark.parametrize("error", [RuntimeError("503 unavailable"), TimeoutError("30 s")])
def test_failed_call_gives_the_safe_default_and_logs_the_error(error, caplog):
    """S1.4.2 AC3 (fails, or takes longer than 30 s: the SDK's timeout raises; a timeout is
    retried once since S1.9.1, so the fake fails twice)"""
    with caplog.at_level(logging.WARNING, logger="game_smoke_tester.vision"):
        decision = Decider(call_model=FakeModel(error, error)).decide(SCREENSHOT, "play", [])

    assert decision.action == SAFE_DEFAULT
    assert decision.cost_usd == 0
    assert str(error) in decision.problem and str(error) in caplog.text


def test_three_failed_calls_in_a_row_is_an_agent_error():
    """S1.4.2 AC3 (after 3 failures in a row the game ends as "agent error")"""
    decider = Decider(call_model=FakeModel(*[RuntimeError("down")] * 3))
    decider.decide(SCREENSHOT, "play", [])
    decider.decide(SCREENSHOT, "play", [])

    with pytest.raises(AgentError, match="3 model calls failed in a row.*down"):
        decider.decide(SCREENSHOT, "play", [])


def test_a_good_call_resets_the_failure_count():
    """S1.4.2 AC3 (only failures in a row count)"""
    failure = RuntimeError("blip")
    decider = Decider(call_model=FakeModel(failure, failure, reply(GOOD), failure, failure))

    for _ in range(5):
        decider.decide(SCREENSHOT, "play", [])  # never 3 in a row: no AgentError


def test_unusable_replies_are_not_call_failures():
    """S1.4.2 AC3 (a bad reply is AC2's safe default, not a failed call)"""
    decider = Decider(call_model=FakeModel(*[reply("")] * 4))

    for _ in range(4):
        assert decider.decide(SCREENSHOT, "play", []).action == SAFE_DEFAULT


# --- S1.4.2 AC4: the real model returns a valid action for a real title screen ---


@pytest.mark.costs_money
def test_real_model_returns_a_valid_action_for_a_real_title_screen():
    """S1.4.2 AC4 (costs money: a fraction of a cent; needs GEMINI_API_KEY and a screenshot
    saved from the manual run in tests/data/local/, which git ignores)"""
    assert TITLE_SCREEN.exists(), f"save a real title-screen capture as {TITLE_SCREEN}"

    decision = Decider().decide(Image.open(TITLE_SCREEN), "reach gameplay", [])

    assert decision.problem is None, decision.problem
    assert decision.screen_type in SCREEN_TYPES
    assert decision.reason
    assert decision.cost_usd > 0


# --- S1.4.6 AC1: the "play" prompt says to head for objectives and press prompted buttons ---


def test_play_prompt_says_to_head_for_objectives_and_press_the_prompted_button():
    """S1.4.6 AC1 (what the model is sent for the "play" goal)"""
    from game_smoke_tester.vision import SYSTEM_INSTRUCTION

    model = FakeModel(reply(GOOD))
    Decider(model).decide(SCREENSHOT, "play", [])
    sent = (SYSTEM_INSTRUCTION + "\n" + model.calls[0][1]).lower()

    for words in ("objective markers", "waypoints", "button prompts", "head for them"):
        assert words in sent, words
    assert "press the button" in sent and "prompt shows" in sent


# --- S1.4.6 AC2: notes from earlier replies (up to 10, newest kept) go with the next prompt ---


def note_reply(note) -> ModelReply:
    return reply({**GOOD, "note": note})


def test_notes_from_earlier_replies_are_sent_with_the_next_prompt():
    """S1.4.6 AC2"""
    model = FakeModel(note_reply("Y = inspect"), note_reply("B closes popups"), reply(GOOD))
    decider = Decider(model)

    first = decider.decide(SCREENSHOT, "play", [])
    decider.decide(SCREENSHOT, "play", [])
    decider.decide(SCREENSHOT, "play", [])

    assert first.note == "Y = inspect"
    assert "Y = inspect" not in model.calls[0][1]  # no notes before the first reply
    third_prompt = model.calls[2][1]
    assert third_prompt.index("Y = inspect") < third_prompt.index("B closes popups")


def test_only_the_newest_10_notes_are_kept_and_a_repeat_moves_to_the_newest():
    """S1.4.6 AC2 (more than 10 notes; a note repeated)"""
    notes = [f"note {n}" for n in range(12)] + ["note 3"]
    model = FakeModel(*[note_reply(note) for note in notes], reply(GOOD))
    decider = Decider(model)

    for _ in range(len(notes) + 1):
        decider.decide(SCREENSHOT, "play", [])

    last_prompt = model.calls[-1][1]
    # 12 notes keep notes 2-11; the repeated "note 3" then moves to the newest place.
    for dropped in ("note 0", "note 1"):
        assert f"- {dropped}\n" not in last_prompt + "\n"
    for kept in ("note 2", "note 4", "note 11", "note 3"):
        assert f"- {kept}" in last_prompt
    assert last_prompt.count("- note 3") == 1
    assert last_prompt.index("- note 11") < last_prompt.index("- note 3")


@pytest.mark.parametrize("bad_note", ["", "   ", 42, None, ["Y"]])
def test_a_blank_or_bad_note_is_ignored_not_an_unusable_reply(bad_note):
    """S1.4.6 AC2 (edge: empty or wrong-typed note)"""
    model = FakeModel(note_reply(bad_note), reply(GOOD))
    decider = Decider(model)

    first = decider.decide(SCREENSHOT, "play", [])
    decider.decide(SCREENSHOT, "play", [])

    assert first.problem is None and first.note is None
    assert "Notes" not in model.calls[1][1]


def test_a_very_long_note_is_cut_to_200_characters():
    """S1.4.6 AC2 (edge: the largest note the model might send)"""
    model = FakeModel(note_reply("x" * 5000), reply(GOOD))
    decider = Decider(model)

    first = decider.decide(SCREENSHOT, "play", [])
    decider.decide(SCREENSHOT, "play", [])

    assert first.note == "x" * 200
    assert "x" * 201 not in model.calls[1][1]


# --- S1.7.1: the game's hint goes with the "play" prompt ---

HINT = "Objectives show as a white circle."


def test_play_prompt_carries_the_games_hint_after_the_goal():
    """S1.7.1 AC1"""
    model = FakeModel(reply(GOOD))
    Decider(model).decide(SCREENSHOT, "play", [], hint=HINT)

    lines = model.calls[0][1].splitlines()
    assert lines[0] == 'Goal: "play".'
    assert lines[1] == f"Hint for this game: {HINT}"


def test_the_hint_is_not_sent_while_reaching_gameplay():
    """S1.7.1 AC1 (the hint is for play only; design F1.7)"""
    model = FakeModel(reply(GOOD))
    Decider(model).decide(SCREENSHOT, "reach gameplay", [], hint=HINT)

    assert "Hint" not in model.calls[0][1]


def test_no_hint_leaves_the_play_prompt_unchanged():
    """S1.7.1 AC2"""
    model = FakeModel(reply(GOOD))
    Decider(model).decide(SCREENSHOT, "play", [], hint=None)

    assert model.calls[0][1] == 'Goal: "play".\nChoose the next action for this screenshot.'


# --- S1.7.3: a target kept across steps while playing ---


def target_reply(target=None, status=None) -> ModelReply:
    payload = dict(GOOD)
    if target is not None:
        payload["target"] = target
    if status is not None:
        payload["target_status"] = status
    return reply(payload)


def play_prompts(*replies) -> tuple[list[str], list]:
    """The prompts sent for len(replies) + 1 play steps, and the decisions."""
    model = FakeModel(*replies, reply(GOOD))
    decider = Decider(model)
    decisions = [decider.decide(SCREENSHOT, "play", []) for _ in range(len(replies) + 1)]
    return [prompt for _, prompt in model.calls], decisions


def test_a_named_target_is_sent_with_the_next_prompt():
    """S1.7.3 AC1"""
    prompts, decisions = play_prompts(target_reply("white circle on the counter"))

    assert "Current target" not in prompts[0]
    assert "Current target: white circle on the counter" in prompts[1].splitlines()
    assert decisions[0].target is None
    assert decisions[1].target == "white circle on the counter"


def test_the_target_line_comes_after_the_hint():
    """S1.7.3 AC1 (prompt order: goal, hint, target; design F1.7)"""
    model = FakeModel(target_reply("the door"), reply(GOOD))
    decider = Decider(model)
    decider.decide(SCREENSHOT, "play", [], hint="Head for doors.")
    decider.decide(SCREENSHOT, "play", [], hint="Head for doors.")

    lines = model.calls[1][1].splitlines()
    assert lines[:3] == [
        'Goal: "play".',
        "Hint for this game: Head for doors.",
        "Current target: the door",
    ]


@pytest.mark.parametrize("status", ["reached", "abandoned"])
def test_a_target_marked_reached_or_abandoned_is_not_sent_again(status):
    """S1.7.3 AC2"""
    prompts, decisions = play_prompts(target_reply("the door"), target_reply(status=status))

    assert "Current target: the door" in prompts[1]
    assert "Current target" not in prompts[2]
    assert decisions[2].target is None


def test_a_target_named_in_the_reply_that_ends_one_is_ignored():
    """S1.7.3 AC2 (edge: reached and a new target in one reply; design F1.7)"""
    prompts, _ = play_prompts(target_reply("the door"), target_reply("the stairs", "reached"))

    assert "Current target: the door" in prompts[1]
    assert "Current target" not in prompts[2]


@pytest.mark.parametrize("bad_target", ["", "   ", 42, None, ["door"]])
def test_a_blank_or_bad_target_is_ignored(bad_target):
    """S1.7.3 AC3 (blank or not text: the reply is still usable and the kept target stays)"""
    prompts, decisions = play_prompts(
        target_reply("the door"), reply({**GOOD, "target": bad_target})
    )

    assert decisions[1].problem is None
    assert "Current target: the door" in prompts[2]


def test_a_very_long_target_is_cut_to_200_characters():
    """S1.7.3 AC3 (the largest target the model might send)"""
    prompts, decisions = play_prompts(target_reply("y" * 5000))

    assert decisions[1].target == "y" * 200
    assert "y" * 201 not in prompts[1]


def test_a_reply_with_no_target_keeps_the_current_one():
    """S1.7.3 AC4"""
    prompts, _ = play_prompts(target_reply("the door"), reply(GOOD), reply(GOOD))

    assert "Current target: the door" in prompts[2]
    assert "Current target: the door" in prompts[3]


@pytest.mark.parametrize("status", ["done", 5, ""])
def test_an_unknown_target_status_is_ignored(status):
    """S1.7.3 AC2 (edge: only "reached" or "abandoned" end a target)"""
    prompts, _ = play_prompts(target_reply("the door"), target_reply(status=status))

    assert "Current target: the door" in prompts[2]


def test_a_failed_or_unusable_reply_keeps_the_current_target():
    """S1.7.3 AC4 (edge: a step that didn't get a usable reply)"""
    prompts, _ = play_prompts(target_reply("the door"), RuntimeError("timeout"), reply("not json"))

    assert "Current target: the door" in prompts[3]


def test_targets_are_not_kept_or_sent_while_reaching_gameplay():
    """S1.7.3 AC1 (targets are for play only; design F1.7)"""
    model = FakeModel(target_reply("Continue button"), reply(GOOD), reply(GOOD))
    decider = Decider(model)

    decider.decide(SCREENSHOT, "reach gameplay", [])
    second = decider.decide(SCREENSHOT, "reach gameplay", [])
    decider.decide(SCREENSHOT, "play", [])

    assert second.target is None
    assert all("Current target" not in prompt for _, prompt in model.calls)


def test_the_model_is_told_to_name_its_target_and_mark_it_reached_or_abandoned():
    """S1.7.3 AC1-AC2 (the instruction and reply schema the model gets)"""
    from game_smoke_tester.vision import REPLY_SCHEMA, SYSTEM_INSTRUCTION

    assert "target" in SYSTEM_INSTRUCTION
    assert '"reached"' in SYSTEM_INSTRUCTION and '"abandoned"' in SYSTEM_INSTRUCTION
    assert REPLY_SCHEMA["properties"]["target"] == {"type": "string"}
    assert REPLY_SCHEMA["properties"]["target_status"]["enum"] == ["abandoned", "reached"]
    assert "target" not in REPLY_SCHEMA["required"]


# --- S1.7.4: the stuck notice in the "play" prompt ---

STUCK = [
    Action(kind="stick", stick="left", direction="right", duration_s=1),
    Action(kind="press", button="a"),
    Action(kind="hold", button="x", duration_s=0.5),
]


def test_the_stuck_notice_lists_the_3_actions_after_the_target():
    """S1.7.4 AC1 (the prompt says it seems stuck and lists those 3 actions)"""
    model = FakeModel(target_reply("the ledge"), reply(GOOD))
    decider = Decider(model)
    decider.decide(SCREENSHOT, "play", [])
    decider.decide(SCREENSHOT, "play", [], stuck=STUCK)

    lines = model.calls[1][1].splitlines()
    assert lines[1] == "Current target: the ledge"
    assert lines[2] == (
        "You seem stuck: your last 3 actions barely changed the screen: "
        "left stick right; press a; hold x. Try something different (another direction, "
        'the camera, another button), or set target_status to "abandoned".'
    )


def test_no_stuck_actions_adds_nothing_about_being_stuck():
    """S1.7.4 AC2"""
    model = FakeModel(reply(GOOD))
    Decider(model).decide(SCREENSHOT, "play", [], stuck=None)

    assert model.calls[0][1] == 'Goal: "play".\nChoose the next action for this screenshot.'


def test_the_stuck_notice_is_never_sent_while_reaching_gameplay():
    """S1.7.4 AC3"""
    model = FakeModel(reply(GOOD))
    Decider(model).decide(SCREENSHOT, "reach gameplay", [], stuck=STUCK)

    assert "stuck" not in model.calls[0][1]


def test_a_new_target_does_not_replace_the_kept_one_until_it_is_ended():
    """S1.7.3 AC6 (stick to one marker: in S1.7.5's first run it switched about 8 times)"""
    prompts, _ = play_prompts(
        target_reply("circle on the kitchen wall"),
        target_reply("circle by the sofa"),
        target_reply(status="abandoned"),
        target_reply("circle by the sofa"),
    )

    assert "Current target: circle on the kitchen wall" in prompts[2]
    assert "Current target" not in prompts[3]
    assert "Current target: circle by the sofa" in prompts[4]


def test_the_model_is_told_to_keep_its_target_until_reached_or_abandoned():
    """S1.7.3 AC6 (the instruction matches the rule)"""
    from game_smoke_tester.vision import SYSTEM_INSTRUCTION

    text = " ".join(SYSTEM_INSTRUCTION.split())
    assert "Keep it until it's reached or abandoned" in text
    assert "a new target counts only after that" in text


# --- S1.7.6: walking around obstacles ---


def test_play_instructions_say_to_walk_around_what_blocks_the_way():
    """S1.7.6 AC1"""
    from game_smoke_tester.vision import SYSTEM_INSTRUCTION

    text = " ".join(SYSTEM_INSTRUCTION.split())
    assert (
        "If something blocks the straight line to your target (a counter, furniture, a wall), "
        "don't push into it: walk around it along the open floor, on the side with the "
        "clearer path, then head for the target again."
    ) in text


# --- S1.8.2 AC1: the agent calls the chosen model, and costs it at that model's prices ---


class FakeGenaiClient:
    """Stands in for google.genai.Client: records each generate_content call, no network."""

    calls: list[dict] = []

    def __init__(self, **kwargs):
        self.models = self

    def generate_content(self, model, contents, config):
        FakeGenaiClient.calls.append({"model": model, "config": config})

        class Usage:
            prompt_token_count, candidates_token_count, thoughts_token_count = 2000, 60, 40

        class Response:
            text, usage_metadata = "{}", Usage()

        return Response()


def test_the_agent_calls_gemini_4_hydrogen(monkeypatch):
    """S1.8.2 AC1 (the model chosen in S1.8.1, decisions 2026-11-30)"""
    from google import genai

    from game_smoke_tester import vision

    monkeypatch.setenv(vision.API_KEY_VARIABLE, "test-key-not-real")
    monkeypatch.setattr(genai, "Client", FakeGenaiClient)
    FakeGenaiClient.calls = []

    reply = vision.gemini_caller()(b"jpeg", "prompt")

    assert [call["model"] for call in FakeGenaiClient.calls] == ["gemini-4-hydrogen"]
    assert (reply.input_tokens, reply.output_tokens) == (2000, 100)  # thinking counts as output


def test_cost_is_worked_out_at_gemini_4_hydrogens_prices():
    """S1.8.2 AC1 ($1.50 a million input tokens, $7.50 a million output tokens, thinking
    included; the same as 3.8 Flash's 2027 prices, checked 2026-11-30)"""
    assert cost_usd(ModelReply("", input_tokens=1_000_000, output_tokens=0)) == pytest.approx(1.50)
    assert cost_usd(ModelReply("", input_tokens=0, output_tokens=1_000_000)) == pytest.approx(7.50)
    assert cost_usd(ModelReply("", input_tokens=0, output_tokens=0)) == 0


# --- S1.8.2 AC3: on a title or main menu, continue the saved game; a new game only without one ---


def test_reach_gameplay_says_to_continue_and_start_a_new_game_only_without_a_save():
    """S1.8.2 AC3 (Hydrogen's first real run followed "start a new game" in South of
    Midnight, replacing the owner's place in the game)"""
    from game_smoke_tester.vision import SYSTEM_INSTRUCTION

    model = FakeModel(reply(GOOD))
    Decider(model).decide(SCREENSHOT, "reach gameplay", [])
    sent = " ".join((SYSTEM_INSTRUCTION + "\n" + model.calls[0][1]).lower().split())

    assert "continue, resume or load" in sent
    assert "new game only when there's none" in sent
    assert "start a new game." not in sent  # the old, unconditional line


# --- S1.9.1: a timed-out call is tried again once ---

TIMED_OUT = TimeoutError("504 DEADLINE_EXCEEDED: Deadline expired before operation could complete.")


def test_a_timed_out_call_is_retried_once_and_the_step_uses_the_retry(caplog):
    """S1.9.1 AC1"""
    model = FakeModel(TIMED_OUT, reply(GOOD, 2000, 100))

    with caplog.at_level(logging.WARNING, logger="game_smoke_tester.vision"):
        decision = Decider(call_model=model).decide(SCREENSHOT, "play", [])

    assert len(model.calls) == 2 and model.calls[0] == model.calls[1]  # the same request again
    assert decision.action == Action(kind="press", button="a") and decision.problem is None
    assert "DEADLINE_EXCEEDED" in decision.retried
    assert decision.cost_usd == pytest.approx(0.00375)  # the timed-out call has no tokens: $0
    assert "retrying once" in caplog.text


@pytest.mark.parametrize(
    "error", [TIMED_OUT, TimeoutError("30 s"), RuntimeError("Request timed out")]
)
def test_the_kinds_of_timeout_are_all_retried(error):
    """S1.9.1 AC1 (the server's 504 DEADLINE_EXCEEDED, Python's TimeoutError, the SDK's
    "timed out")"""
    model = FakeModel(error, reply(GOOD))

    decision = Decider(call_model=model).decide(SCREENSHOT, "play", [])

    assert len(model.calls) == 2 and decision.problem is None


def test_two_timeouts_in_a_row_fall_back_to_the_safe_wait():
    """S1.9.1 AC2"""
    model = FakeModel(TIMED_OUT, TimeoutError("again"), reply(GOOD))
    decider = Decider(call_model=model)

    decision = decider.decide(SCREENSHOT, "play", [])

    assert len(model.calls) == 2  # one retry, no more
    assert decision.action == SAFE_DEFAULT and decision.cost_usd == 0
    assert "again" in decision.problem and "DEADLINE_EXCEEDED" in decision.problem
    assert decider.decide(SCREENSHOT, "play", []).problem is None  # the next step goes on


def test_two_timeouts_count_as_one_failed_step_toward_the_agent_error():
    """S1.9.1 AC2 (as now: 3 failed steps in a row, not 3 calls, end the game)"""
    decider = Decider(call_model=FakeModel(*[TIMED_OUT] * 6))
    decider.decide(SCREENSHOT, "play", [])
    decider.decide(SCREENSHOT, "play", [])

    with pytest.raises(AgentError, match="3 model calls failed in a row"):
        decider.decide(SCREENSHOT, "play", [])


@pytest.mark.parametrize(
    "first", [RuntimeError("503 unavailable"), reply(""), reply({"screen_type": "menu"})]
)
def test_other_failures_and_unusable_replies_are_not_retried(first):
    """S1.9.1 AC3 (only a timeout gets a second try)"""
    model = FakeModel(first, reply(GOOD))

    decision = Decider(call_model=model).decide(SCREENSHOT, "play", [])

    assert len(model.calls) == 1 and decision.action == SAFE_DEFAULT
    assert decision.retried is None


def test_no_retry_when_the_cost_cap_is_reached():
    """S1.9.1 AC4 (the agent says whether another call may be made)"""
    model = FakeModel(TIMED_OUT, reply(GOOD))

    decision = Decider(call_model=model).decide(SCREENSHOT, "play", [], may_retry=lambda: False)

    assert len(model.calls) == 1 and decision.action == SAFE_DEFAULT
    assert "DEADLINE_EXCEEDED" in decision.problem and decision.retried is None


# --- S1.9.2 AC1: the 4th call in the run that answers 503 stops the agent, naming the model ---

# As the SDK raised it in the Phase 4 exit run (2026-12-07).
UNAVAILABLE = RuntimeError(
    "503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently "
    "experiencing high demand.', 'status': 'UNAVAILABLE'}}"
)


class Count:
    """Stands in for Budget.count_unavailable: counts and returns the total so far."""

    def __init__(self, start=0):
        self.total = start

    def __call__(self) -> int:
        self.total += 1
        return self.total


def test_the_fourth_503_in_the_run_stops_the_agent_and_names_the_model():
    """S1.9.2 AC1 (not in a row: good replies between them)"""
    model = FakeModel(*[UNAVAILABLE, reply(GOOD)] * 3, UNAVAILABLE)
    decider, count = Decider(call_model=model), Count()

    for _ in range(6):
        decider.decide(SCREENSHOT, "play", [], count_unavailable=count)  # 3 503s: goes on

    with pytest.raises(
        AgentError,
        match=r"gemini-4-hydrogen is unavailable: 4 calls answered 503 UNAVAILABLE; "
        r"last: 503 UNAVAILABLE\. .*high demand",
    ):
        decider.decide(SCREENSHOT, "play", [], count_unavailable=count)


def test_503s_count_across_the_run_not_per_game():
    """S1.9.2 AC1 (the count is the run's: 3 503s in earlier games, the next game's first
    503 is the 4th)"""
    count = Count(start=3)

    with pytest.raises(AgentError, match="4 calls answered 503"):
        Decider(call_model=FakeModel(UNAVAILABLE)).decide(
            SCREENSHOT, "play", [], count_unavailable=count
        )


@pytest.mark.parametrize("error", [RuntimeError("down"), TimeoutError("30 s")])
def test_other_failures_do_not_count_as_503s(error):
    """S1.9.2 AC1 (only a 503 counts; a timeout is retried once, so the fake fails twice)"""
    model = FakeModel(*[error, error, reply(GOOD)] * 4)
    decider, count = Decider(call_model=model), Count()

    for _ in range(8):
        decider.decide(SCREENSHOT, "play", [], count_unavailable=count)

    assert count.total == 0


def test_a_decider_without_a_run_count_counts_its_own_503s():
    """S1.9.2 AC1 (used alone, as in the replay check, the Decider still stops on the 4th)"""
    decider = Decider(call_model=FakeModel(*[UNAVAILABLE, reply(GOOD)] * 3, UNAVAILABLE))
    for _ in range(6):
        decider.decide(SCREENSHOT, "play", [])

    with pytest.raises(AgentError, match="4 calls answered 503"):
        decider.decide(SCREENSHOT, "play", [])


# --- S1.9.2 AC2: the stop after 3 failed calls in a row names the model ---


def test_three_failed_calls_in_a_row_names_the_model():
    """S1.9.2 AC2"""
    decider = Decider(call_model=FakeModel(*[RuntimeError("down")] * 3))
    decider.decide(SCREENSHOT, "play", [])
    decider.decide(SCREENSHOT, "play", [])

    with pytest.raises(
        AgentError, match=r"^3 model calls failed in a row \(gemini-4-hydrogen\); last: down$"
    ):
        decider.decide(SCREENSHOT, "play", [])


def test_three_503s_in_a_row_end_the_game_before_the_fourth():
    """S1.9.2 AC2 (3 in a row is still the game's agent error; the 4th 503 is the run's)"""
    decider, count = Decider(call_model=FakeModel(*[UNAVAILABLE] * 3)), Count()
    decider.decide(SCREENSHOT, "play", [], count_unavailable=count)
    decider.decide(SCREENSHOT, "play", [], count_unavailable=count)

    with pytest.raises(AgentError, match=r"3 model calls failed in a row \(gemini-4-hydrogen\)"):
        decider.decide(SCREENSHOT, "play", [], count_unavailable=count)
    assert count.total == 3


# --- S1.10.1 AC3: the "play" instructions describe the combined action ---


def test_play_instructions_describe_the_move_action():
    """S1.10.1 AC3"""
    from game_smoke_tester.vision import REPLY_SCHEMA, SYSTEM_INSTRUCTION

    model = FakeModel(reply(GOOD))
    Decider(model).decide(SCREENSHOT, "play", [])
    sent = " ".join((SYSTEM_INSTRUCTION + "\n" + model.calls[0][1]).lower().split())

    assert "move:" in sent and "button_hold_s" in sent
    assert "jump while moving" in sent
    # The S1.10.4 replay: the model left out button and duration_s (8 of 9 frames), so the
    # instructions say all four are needed and show a whole move to copy.
    assert "always needs stick, direction, duration_s and button" in sent
    example = (
        '{"kind": "move", "stick": "left", "direction": "left", "duration_s": 0.8, '
        '"button": "a", "button_hold_s": 0.5}'
    )
    assert example in SYSTEM_INSTRUCTION
    kinds = {shape["properties"]["kind"]["enum"][0]: shape for shape in action_shapes(REPLY_SCHEMA)}
    assert "button_hold_s" in kinds["move"]["properties"]


# --- S1.10.2: move plans: the reply's action plus up to 2 "then" actions, while playing ---

JUMP_RIGHT = {
    "kind": "move", "stick": "left", "direction": "right", "duration_s": 0.8, "button": "a",
}  # fmt: skip
ATTACK = {"kind": "press", "button": "x"}
STEER = {"kind": "stick", "stick": "left", "direction": "left", "duration_s": 0.5}


def plan_reply(then, action=JUMP_RIGHT):
    return reply({"screen_type": "gameplay", "reason": "ledge", "action": action, "then": then})


@pytest.mark.parametrize("then", [[], [ATTACK], [ATTACK, STEER]], ids=["no then", "one", "two"])
def test_a_plan_of_1_to_3_actions_is_kept_in_order(then):
    """S1.10.2 AC1"""
    decision = Decider(FakeModel(plan_reply(then))).decide(SCREENSHOT, "play", [])

    assert decision.action == Action(**JUMP_RIGHT)
    assert decision.then == tuple(Action(**fields) for fields in then)
    assert decision.dropped is None and decision.problem is None


def test_a_reply_without_then_has_no_plan():
    """S1.10.2 AC1 (edge: older-style replies)"""
    decision = Decider(FakeModel(reply(GOOD))).decide(SCREENSHOT, "play", [])

    assert decision.then == () and decision.dropped is None


def test_more_than_2_then_actions_keeps_the_first_2_and_notes_the_rest():
    """S1.10.2 AC2 (more than 3 actions in all)"""
    then = [ATTACK, STEER, {"kind": "press", "button": "y"}, ATTACK]

    decision = Decider(FakeModel(plan_reply(then))).decide(SCREENSHOT, "play", [])

    assert decision.then == (Action(**ATTACK), Action(**STEER))
    assert "then[2]" in decision.dropped and "then[3]" in decision.dropped


def test_a_bad_then_action_is_dropped_and_the_good_ones_kept():
    """S1.10.2 AC2 (an invalid one among them)"""
    then = [{"kind": "press", "button": "z"}, "jump", {"kind": "fly"}, ATTACK]

    decision = Decider(FakeModel(plan_reply(then))).decide(SCREENSHOT, "play", [])

    assert decision.then == (Action(**ATTACK),)
    for where in ("then[0]", "then[1]", "then[2]"):
        assert where in decision.dropped
    assert "unknown button 'z'" in decision.dropped and decision.problem is None


def test_a_bad_main_action_makes_the_whole_reply_unusable_as_now():
    """S1.10.2 AC2 (the reply's action must be good)"""
    bad = {"kind": "press", "button": "z"}

    decision = Decider(FakeModel(plan_reply([ATTACK], action=bad))).decide(SCREENSHOT, "play", [])

    assert decision.action == SAFE_DEFAULT and "unusable reply" in decision.problem
    assert decision.then == ()


def test_a_plan_lasts_at_most_10_s():
    """S1.10.2 AC2 (the action that would take the plan past 10 s is dropped, with the rest)"""
    long_steer = {**STEER, "duration_s": 6}
    then = [long_steer, long_steer]  # 0.8 + 6 = 6.8 s kept; another 6 would make 12.8 s

    decision = Decider(FakeModel(plan_reply(then))).decide(SCREENSHOT, "play", [])

    assert decision.then == (Action(**long_steer),)
    assert "then[1]" in decision.dropped and "10 s" in decision.dropped


def test_then_that_is_not_a_list_is_dropped():
    """S1.10.2 AC2 (edge: a malformed then)"""
    decision = Decider(FakeModel(plan_reply(ATTACK))).decide(SCREENSHOT, "play", [])

    assert decision.then == () and "then" in decision.dropped
    assert decision.action == Action(**JUMP_RIGHT)


def test_reaching_gameplay_refuses_a_move_and_drops_then():
    """S1.10.2 AC5 (plans and combined actions only while playing)"""
    menu = {"screen_type": "menu", "reason": "x", "action": JUMP_RIGHT, "then": [ATTACK]}

    decision = Decider(FakeModel(reply(menu))).decide(SCREENSHOT, "reach gameplay", [])

    assert decision.action == SAFE_DEFAULT and "move" in decision.problem
    assert decision.then == ()


def test_reaching_gameplay_drops_then_but_keeps_a_plain_action():
    """S1.10.2 AC5 (a press with a then: the press stands, the then is dropped)"""
    menu = {"screen_type": "menu", "reason": "x", "action": ATTACK, "then": [STEER]}

    decision = Decider(FakeModel(reply(menu))).decide(SCREENSHOT, "reach gameplay", [])

    assert decision.action == Action(**ATTACK) and decision.problem is None
    assert decision.then == () and "only while playing" in decision.dropped


def test_play_instructions_describe_then():
    """S1.10.2 AC1 (the model is told about plans, in the play part only)"""
    from game_smoke_tester.vision import REPLY_SCHEMA, SYSTEM_INSTRUCTION

    text = " ".join(SYSTEM_INSTRUCTION.lower().split())
    play_part = text[text.index('- "play"') :]
    assert "then:" in play_part and "up to 2" in play_part
    assert REPLY_SCHEMA["properties"]["then"]["type"] == "array"


# --- S1.10.4 (S1.10.1 AC1, S1.10.2 AC1): the reply schema requires each kind's own fields ---


def action_shapes(schema: dict) -> list[dict]:
    """The per-kind shapes an action may take in the reply schema."""
    return schema["properties"]["action"]["anyOf"]


def test_the_reply_schema_requires_each_kinds_fields():
    """S1.10.1 AC1 in the reply schema (the S1.10.4 replay: told only in words, the model left
    out a move's button and duration_s in 8 of 9 replies)"""
    from game_smoke_tester.controller import KIND_FIELDS, OPTIONAL_KIND_FIELDS
    from game_smoke_tester.vision import REPLY_SCHEMA

    shapes = {
        shape["properties"]["kind"]["enum"][0]: shape for shape in action_shapes(REPLY_SCHEMA)
    }

    assert set(shapes) == set(KIND_FIELDS)
    for kind, shape in shapes.items():
        assert set(shape["required"]) == {"kind", *KIND_FIELDS[kind]}, kind
        allowed = {"kind", *KIND_FIELDS[kind], *OPTIONAL_KIND_FIELDS.get(kind, set())}
        assert set(shape["properties"]) == allowed, kind
    assert shapes["move"]["required"] == ["kind", "button", "direction", "duration_s", "stick"]


def test_then_items_take_the_same_per_kind_shapes():
    """S1.10.2 AC1 in the reply schema"""
    from game_smoke_tester.vision import REPLY_SCHEMA

    assert REPLY_SCHEMA["properties"]["then"]["items"] == REPLY_SCHEMA["properties"]["action"]


# --- S5.3.2: the model's reply, as received, for the live feed ---


def test_the_decision_keeps_the_reply_text_as_received():
    """S5.3.2 AC1: the page shows the reply."""
    text = json.dumps(GOOD)
    decision = Decider(call_model=FakeModel(reply(text))).decide(SCREENSHOT, "play", [])
    assert decision.reply == text


def test_an_unusable_reply_is_kept_so_the_page_shows_what_came_back():
    """S5.3.2 AC2: an unusable reply is shown as such, with what the model said."""
    decision = Decider(call_model=FakeModel(reply("<b>not json</b>"))).decide(
        SCREENSHOT, "play", []
    )
    assert decision.problem.startswith("unusable reply")
    assert decision.reply == "<b>not json</b>"


def test_a_failed_call_has_no_reply():
    """S5.3.2 AC2: a timeout gives no reply to show."""
    error = TimeoutError("30 s")
    decision = Decider(call_model=FakeModel(error, error)).decide(SCREENSHOT, "play", [])
    assert decision.reply is None


def test_a_very_long_reply_is_cut_to_4000_characters():
    """S5.3.2 (worst case): a runaway reply doesn't bloat every step line."""
    text = json.dumps({**GOOD, "reason": "r" * 9000})
    decision = Decider(call_model=FakeModel(reply(text))).decide(SCREENSHOT, "play", [])
    assert decision.reply == text[:4000]
