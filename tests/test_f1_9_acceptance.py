"""F1.9 acceptance test: a timed-out model call is tried again, and the step uses the answer.

The agent loop (run_agent) with the real Decider and RunLog, a fake model
that times out once and then answers, and the fake clock, controller and
capture from test_agent.py. Built for F1.9.
"""

import json

import pytest

from game_smoke_tester.agent import Budget, StopSignal, run_agent
from game_smoke_tester.controller import Action
from game_smoke_tester.run_log import RunLog
from game_smoke_tester.vision import Decider
from tests.test_agent import GAME, FakeCapture, FakeClock, FakeController
from tests.test_vision import FakeModel, reply

TIMEOUT = TimeoutError("504 DEADLINE_EXCEEDED: Deadline expired before operation could complete.")
MENU_PRESS_A = {
    "screen_type": "menu",
    "reason": "Main menu: Continue is highlighted",
    "action": {"kind": "press", "button": "a"},
}


@pytest.mark.xfail(reason="F1.9 isn't built yet", strict=True)
def test_a_timed_out_call_is_retried_and_the_step_uses_the_answer(tmp_path):
    """F1.9 Done when"""
    clock = FakeClock()
    model = FakeModel(TIMEOUT, *[reply(MENU_PRESS_A)] * 200)
    controller = FakeController(clock)
    log_path = tmp_path / "run_log.jsonl"
    with RunLog(log_path) as log:
        log.meta(game=GAME.name, settings={}, versions={})
        run_agent(
            GAME, FakeCapture(), controller, Budget(cap_usd=100), log,
            StopSignal(), Decider(call_model=model), clock=clock,
        )  # fmt: skip

    first_step = next(
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if json.loads(line)["type"] == "step"
    )
    assert first_step["action"] == {"kind": "press", "button": "a"}
    assert first_step["problem"] is None
    assert "DEADLINE_EXCEEDED" in first_step["retried"]
    assert controller.actions[0] == Action(kind="press", button="a")
