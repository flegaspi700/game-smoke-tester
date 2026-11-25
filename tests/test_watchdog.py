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
