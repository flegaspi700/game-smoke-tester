"""Integration tests for game_smoke_tester.watchdog against the stand-in game (S2.1.1, S2.1.2).

Each test launches the real stand-in game through the launcher, watches it
with a real Watchdog writing to a real run log, and makes the game exit
(--exit-after) or stop taking window messages (--hang-after, --hang-for).
"""

import json
import sys
import time
import uuid
from pathlib import Path

import psutil
import pytest

from game_smoke_tester.agent import StopSignal
from game_smoke_tester.config import GameConfig
from game_smoke_tester.launcher import close, launch
from game_smoke_tester.run_log import RunLog
from game_smoke_tester.watchdog import Watchdog
from tests.tagged import end_tagged

STAND_IN_GAME = Path(__file__).parent / "stand_in_game.py"


@pytest.fixture
def start_game():
    """Launch the stand-in game with the given options; everything it started is ended after."""
    tags = []

    def start(*args: str):
        tag = uuid.uuid4().hex
        tags.append(tag)
        config = GameConfig(
            name="Stand-in game",
            app_id=None,
            command=[sys.executable, str(STAND_IN_GAME), *args, "--tag", tag],
            process=None,
        )
        return launch(config, timeout_s=30)

    yield start
    for tag in tags:
        end_tagged(tag)


@pytest.fixture
def run_log(tmp_path):
    with RunLog(tmp_path / "run_log.jsonl") as log:
        log.meta(game="Stand-in game", settings={}, versions={})
        yield log


def issues(run_log: RunLog) -> list[dict]:
    lines = [json.loads(line) for line in run_log.path.read_text(encoding="utf-8").splitlines()]
    return [line for line in lines if line["type"] == "issue"]


# --- S2.1.1 AC1: a game exiting by itself: a crash with time and exit code; the session stops ---


def test_a_game_exiting_by_itself_is_a_crash_with_its_time_and_exit_code(start_game, run_log):
    """S2.1.1 AC1"""
    game = start_game("--exit-after", "6")  # about 2 s after the launch returns
    stop = StopSignal()
    started = time.monotonic()

    with Watchdog(game, run_log, stop, started):
        assert stop.wait(timeout=15), "the watchdog didn't stop the session"
        seen_at_s = time.monotonic() - started

    [crash] = issues(run_log)
    assert crash["kind"] == "crash" and crash["detail"] == {"exit_code": 3}
    assert seen_at_s - 0.6 <= crash["at_s"] <= seen_at_s
    assert stop.reason == "crash"


def test_a_game_already_gone_when_watching_starts_is_a_crash_at_once(start_game, run_log):
    """S2.1.1 AC1 (edge: it exited before the watchdog started; its exit code is unknown)"""
    game = start_game()
    psutil.Process(game.pid).kill()
    psutil.Process(game.pid).wait(timeout=5)
    stop = StopSignal()

    with Watchdog(game, run_log, stop, time.monotonic()):
        assert stop.wait(timeout=5)

    [crash] = issues(run_log)
    assert crash["kind"] == "crash" and crash["at_s"] < 1
    assert stop.reason == "crash"


# --- S2.1.1 AC2: the game exits because the tester closed it: no crash ---


def test_the_tester_closing_the_game_is_not_a_crash(start_game, run_log):
    """S2.1.1 AC2 (the watchdog ends with the session, before the tester closes the game)"""
    game = start_game()
    stop = StopSignal()

    with Watchdog(game, run_log, stop, time.monotonic()):
        time.sleep(1.5)
    closed = close(game, timeout_s=5)
    time.sleep(1)  # time for a watchdog that was still running to notice the exit

    assert closed.already_exited is False
    assert issues(run_log) == []
    assert not stop.is_set()


# --- S2.1.2: hangs. The stand-in stops taking window messages --hang-after S after its window
# opens; the launch returns once the window has stayed put for 3 s, so a hang 4 s after it opens
# starts about 0.5-1 s into the watch. Windows calls the window hung 5 s into the stall. ---


def hang_lines(run_log: RunLog) -> list[dict]:
    return [issue for issue in issues(run_log) if issue["kind"] == "hang"]


def test_an_8_second_hang_is_recorded_with_its_start_and_duration(start_game, run_log):
    """S2.1.2 AC1 (it recovers: one hang, play goes on)"""
    game = start_game("--hang-after", "4", "--hang-for", "8")
    stop = StopSignal()

    with Watchdog(game, run_log, stop, time.monotonic()):
        time.sleep(12)

    [hang] = hang_lines(run_log)
    assert -0.5 <= hang["at_s"] <= 2.5, hang
    assert abs(hang["detail"]["duration_s"] - 8) <= 1.5, hang
    assert hang["detail"]["recovered"] is True
    assert not stop.is_set()


def test_a_3_second_stall_is_not_a_hang(start_game, run_log):
    """S2.1.2 AC2"""
    game = start_game("--hang-after", "4", "--hang-for", "3")
    stop = StopSignal()

    with Watchdog(game, run_log, stop, time.monotonic()):
        time.sleep(8)

    assert issues(run_log) == []
    assert not stop.is_set()


def test_a_hang_that_does_not_recover_in_time_stops_the_session(start_game, run_log, monkeypatch):
    """S2.1.2 AC3 (the limit set to 3 s instead of 30 for the test)"""
    from game_smoke_tester import watchdog

    monkeypatch.setattr(watchdog, "HANG_LIMIT_S", 3)
    game = start_game("--hang-after", "4")  # for good
    stop = StopSignal()

    with Watchdog(game, run_log, stop, time.monotonic()):
        assert stop.wait(timeout=20), "the watchdog didn't stop the session"

    [hang] = hang_lines(run_log)
    assert hang["detail"]["recovered"] is False
    assert abs(hang["detail"]["duration_s"] - (watchdog.HANG_THRESHOLD_S + 3)) <= 1, hang
    assert stop.reason == "hang"


def test_a_hang_still_going_when_the_session_ends_is_recorded_so_far(start_game, run_log):
    """S2.1.2 AC1 (edge: the session ends mid-hang, before the limit)"""
    game = start_game("--hang-after", "4")
    stop = StopSignal()
    started = time.monotonic()

    with Watchdog(game, run_log, stop, started):
        time.sleep(9)
        ended_at_s = time.monotonic() - started

    [hang] = hang_lines(run_log)
    assert hang["detail"]["recovered"] is False
    assert abs(hang["at_s"] + hang["detail"]["duration_s"] - ended_at_s) <= 0.7, hang
    assert not stop.is_set()


def test_a_game_that_dies_while_hung_is_a_hang_then_a_crash(start_game, run_log):
    """S2.1.2 AC1 and S2.1.1 AC1 (edge: killed mid-hang, as Windows Error Reporting might)"""
    game = start_game("--hang-after", "4")
    stop = StopSignal()

    with Watchdog(game, run_log, stop, time.monotonic()):
        time.sleep(7.5)  # the hang is seen by now
        psutil.Process(game.pid).kill()
        assert stop.wait(timeout=5)

    assert [issue["kind"] for issue in issues(run_log)] == ["hang", "crash"]
    assert hang_lines(run_log)[0]["detail"]["recovered"] is False
    assert stop.reason == "crash"


# --- B6: Windows calling a window hung while it still answers messages isn't a hang ---


def test_a_window_windows_calls_hung_but_that_still_answers_is_not_a_hang(
    start_game, run_log, monkeypatch
):
    """B6 (South of Midnight: IsHungAppWindow true while the game renders and answers)"""
    from game_smoke_tester import watchdog

    monkeypatch.setattr(watchdog.user32, "IsHungAppWindow", lambda hwnd: True)
    game = start_game()  # responsive throughout
    stop = StopSignal()

    with Watchdog(game, run_log, stop, time.monotonic()):
        time.sleep(7)

    assert issues(run_log) == []
    assert not stop.is_set()
