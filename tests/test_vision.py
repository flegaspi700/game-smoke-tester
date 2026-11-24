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
    """S1.4.2 AC3 (fails, or takes longer than 30 s: the SDK's timeout raises)"""
    with caplog.at_level(logging.WARNING, logger="game_smoke_tester.vision"):
        decision = Decider(call_model=FakeModel(error)).decide(SCREENSHOT, "play", [])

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
