"""F2.1 acceptance test: a crash, then a hang, each recorded once, and the run ends that game.

Two runs of the run command (run.main() with the fake model, as in
test_run.py) against the stand-in game: one told to exit by itself, one
told to stop responding for good. The hang limit is shortened so the hang
run takes seconds, not 35. Until multi-game runs (F1.6), "moves on" means
the run finishes normally: exit code 0, a report, no game left running.
Built for F2.1.
"""

import uuid

import pytest

from game_smoke_tester.run import EXIT_OK, main
from tests.run_helpers import FakeDecider, game_log, run_folders, tagged_still_running, write_config
from tests.tagged import end_tagged

# Expected to fail until F2.1's last story is done (testing.md, Outside-in).
pytestmark = pytest.mark.xfail(reason="F2.1 not built yet: the crash half passes after S2.1.1")

KEY = "AIza-test-key-not-real-789"


@pytest.fixture
def tag():
    value = uuid.uuid4().hex
    yield value
    end_tagged(value)


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", KEY)


def run_stand_in(tmp_path, tag, game_args: tuple[str, ...]) -> tuple[int, list[dict], str]:
    """One run on the stand-in game with game_args, playing up to 1 minute.

    Returns the exit code, the game's run-log lines and the report's text.
    """
    runs = tmp_path / "runs"
    config = write_config(tmp_path, tag, play_time_min=1, game_args=game_args)
    code = main([str(config)], make_decider=FakeDecider, runs_dir=runs)
    [run_folder] = run_folders(runs)
    report = (run_folder / "report.html").read_text(encoding="utf-8")
    return code, game_log(run_folder), report


def issues_of(lines: list[dict]) -> list[dict]:
    return [line for line in lines if line["type"] == "issue"]


def test_a_crash_is_recorded_once_and_the_run_ends_that_game(tmp_path, tag, key):
    """F2.1 Done when (the crash): the stand-in exits by itself with code 3."""
    code, lines, report = run_stand_in(tmp_path, tag, ("--exit-after", "8"))

    assert code == EXIT_OK
    [crash] = issues_of(lines)
    assert crash["kind"] == "crash" and crash["detail"]["exit_code"] == 3
    result = lines[-1]
    assert result["outcome"] == "stopped: crash"
    assert 0 < crash["at_s"] <= result["reached_gameplay_after_s"] + result["played_s"] + 1
    assert "crash at" in report
    assert tagged_still_running(tag) == []


def test_a_hang_is_recorded_once_and_the_run_ends_that_game(tmp_path, tag, key, monkeypatch):
    """F2.1 Done when (the hang): the stand-in stops responding for good."""
    from game_smoke_tester import watchdog

    monkeypatch.setattr(watchdog, "HANG_LIMIT_S", 3)

    code, lines, report = run_stand_in(tmp_path, tag, ("--hang-after", "5"))

    assert code == EXIT_OK
    [hang] = issues_of(lines)
    assert hang["kind"] == "hang" and hang["detail"]["recovered"] is False
    assert hang["detail"]["duration_s"] >= watchdog.HANG_THRESHOLD_S + 3 - 1
    assert lines[-1]["outcome"] == "stopped: hang"
    assert "hang at" in report
    assert tagged_still_running(tag) == []
