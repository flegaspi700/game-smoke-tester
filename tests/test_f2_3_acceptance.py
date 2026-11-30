"""F2.3 acceptance test: a frozen picture, then a black screen, each recorded once.

Two runs of the run command (run.main(), as in test_run.py) against the
stand-in game drawing a moving bar (--animate), told to freeze its picture,
then to go black, for 12 s during play. The fake model presses A every
step, so the agent is sending input throughout. Each problem must be
recorded once, with its type, time and duration. Built for F2.3.
"""

import uuid

import pytest

from game_smoke_tester.controller import Action
from game_smoke_tester.run import EXIT_OK, main
from game_smoke_tester.vision import Decision
from tests.run_helpers import game_log, run_folders, tagged_still_running, write_config
from tests.tagged import end_tagged

KEY = "AIza-test-key-not-real-2300"
PICTURE_KINDS = ("freeze", "black_screen")
PROBLEM_AFTER_S = 6  # after the stand-in's window opens: play has started by then
PROBLEM_FOR_S = 12


class PressingDecider:
    """Reports gameplay and presses A every step: the agent is sending input."""

    def decide(self, screenshot, goal, recent, **context) -> Decision:
        return Decision(Action(kind="press", button="a"), "fake: press A", "gameplay", 0.001)


@pytest.fixture
def tag():
    value = uuid.uuid4().hex
    yield value
    end_tagged(value)


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", KEY)


def picture_issues(tmp_path, tag, problem: str) -> tuple[int, list[dict], str]:
    """One 30 s run on the animated stand-in with problem ("freeze" or "black") for 12 s.

    Returns the exit code, the freeze and black-screen issue lines, and the report's text.
    """
    runs = tmp_path / "runs"
    game_args = (
        "--animate",
        f"--{problem}-after",
        str(PROBLEM_AFTER_S),
        f"--{problem}-for",
        str(PROBLEM_FOR_S),
    )
    config = write_config(tmp_path, tag, play_time_min=0.5, game_args=game_args)
    code = main([str(config)], make_decider=PressingDecider, runs_dir=runs)
    [run_folder] = run_folders(runs)
    lines = game_log(run_folder)
    issues = [ln for ln in lines if ln["type"] == "issue" and ln["kind"] in PICTURE_KINDS]
    return code, issues, (run_folder / "report.html").read_text(encoding="utf-8")


@pytest.mark.xfail(reason="F2.3 isn't built yet", strict=True)
def test_a_frozen_picture_is_recorded_once_with_its_time_and_duration(tmp_path, tag, key):
    """F2.3 Done when (the freeze)"""
    code, issues, report = picture_issues(tmp_path, tag, "freeze")

    assert code == EXIT_OK
    [freeze] = issues
    assert freeze["kind"] == "freeze"
    assert 0 < freeze["at_s"] <= PROBLEM_AFTER_S + 1
    assert PROBLEM_FOR_S - 2 <= freeze["detail"]["duration_s"] <= PROBLEM_FOR_S + 2
    assert "freeze at" in report
    assert tagged_still_running(tag) == []


@pytest.mark.xfail(reason="F2.3 isn't built yet", strict=True)
def test_a_black_screen_is_recorded_once_with_its_time_and_duration(tmp_path, tag, key):
    """F2.3 Done when (the black screen)"""
    code, issues, report = picture_issues(tmp_path, tag, "black")

    assert code == EXIT_OK
    [black] = issues
    assert black["kind"] == "black_screen"
    assert 0 < black["at_s"] <= PROBLEM_AFTER_S + 1
    assert PROBLEM_FOR_S - 2 <= black["detail"]["duration_s"] <= PROBLEM_FOR_S + 2
    assert "black screen at" in report
    assert tagged_still_running(tag) == []
