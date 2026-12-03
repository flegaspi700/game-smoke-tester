"""Tests for panel_run.py: starting, refusing and stopping the panel's one run.

The run command is tests/record_run.py, which only writes down its arguments
and waits for its stop file, so no game runs. Built for S5.2.1.
"""

import json
import sys
import time

import pytest

from game_smoke_tester.panel_run import RunManager, RunRefused
from tests.panel_helpers import write_games

KEY = {"GEMINI_API_KEY": "AIza-test-key-not-real-321"}
RECORD = [sys.executable, "-m", "tests.record_run"]


@pytest.fixture
def manager(tmp_path):
    config = write_games(tmp_path, ["Game A", "Game B", "Game C"], cost_cap_usd=2.5)
    made = RunManager(config, tmp_path / "runs", RECORD, environ=KEY)
    yield made
    made.stop()
    made.wait(timeout_s=30)


def recorded_args(manager: RunManager, folder: str) -> list[str]:
    return json.loads((manager.runs_dir / folder / "args.json").read_text(encoding="utf-8"))


def test_a_confirmed_start_runs_the_picked_games(manager):
    """S5.2.1 AC1: the picked games, in config order, with a stop file and the runs folder."""
    started = manager.start(["Game C", "Game A"], demo=False, confirmed=True)
    args = recorded_args(manager, started["folder"])
    assert args[0] == str(manager.config_path)
    assert args[1:5] == ["--game", "Game A", "--game", "Game C"]
    assert "--play-min" not in args
    assert args[args.index("--runs-dir") + 1] == str(manager.runs_dir)
    assert "--stop-file" in args


def test_a_demo_run_plays_one_minute(manager):
    """S5.2.1 AC1: Demo is about 1 minute of play."""
    started = manager.start(["Game B"], demo=True, confirmed=True)
    args = recorded_args(manager, started["folder"])
    assert args[args.index("--play-min") + 1] == "1"


def test_an_unconfirmed_start_shows_the_cost_cap_and_starts_nothing(manager):
    """S5.2.1 AC1: nothing starts until the cost cap has been confirmed."""
    with pytest.raises(RunRefused) as refused:
        manager.start(["Game A"], demo=False, confirmed=False)
    assert refused.value.status == 400
    assert "$2.50" in str(refused.value)
    assert not manager.runs_dir.exists()


def test_a_second_start_while_a_run_is_going_is_refused(manager):
    """S5.2.1 AC2"""
    manager.start(["Game A"], demo=False, confirmed=True)
    with pytest.raises(RunRefused) as refused:
        manager.start(["Game B"], demo=False, confirmed=True)
    assert refused.value.status == 409
    assert "already going" in str(refused.value)


def test_no_api_key_is_refused_before_anything_starts(tmp_path):
    """S5.2.1 AC4"""
    config = write_games(tmp_path, ["Game A"])
    manager = RunManager(config, tmp_path / "runs", RECORD, environ={})
    with pytest.raises(RunRefused) as refused:
        manager.start(["Game A"], demo=False, confirmed=True)
    assert refused.value.status == 400
    assert str(refused.value) == (
        "GEMINI_API_KEY isn't set: stop the panel and start it with "
        "`uv run --env-file .env python -m game_smoke_tester.panel`"
    )
    assert not (tmp_path / "runs").exists()


@pytest.mark.parametrize(
    ("games", "message"),
    [
        ([], "Pick at least one game"),
        (["Game Z"], "No game named 'Game Z' in the games config"),
        (["Game A", 7], "No game named '7' in the games config"),
    ],
)
def test_bad_game_picks_are_refused(manager, games, message):
    """S5.2.1 (edge): no games, or a name that isn't in the config."""
    with pytest.raises(RunRefused) as refused:
        manager.start(games, demo=False, confirmed=True)
    assert refused.value.status == 400
    assert str(refused.value) == message


def test_stop_ends_the_run_through_its_stop_file(manager):
    """S5.2.1 AC3 (the panel's part): Stop writes the stop file; the run then ends."""
    started = manager.start(["Game A"], demo=False, confirmed=True)
    assert manager.state()["state"] == "running"
    manager.stop()
    manager.wait(timeout_s=10)
    state = manager.state()
    assert state["state"] == "finished"
    assert state["folder"] == started["folder"]


def test_a_new_panel_knows_a_run_an_earlier_one_started(manager, tmp_path):
    """S5.2.1 AC2 (edge): the panel restarted mid-run still refuses a second run, and
    can still stop the first."""
    started = manager.start(["Game A"], demo=False, confirmed=True)
    later = RunManager(manager.config_path, manager.runs_dir, RECORD, environ=KEY)
    assert later.state() == {"state": "running", "folder": started["folder"], "report": None}
    with pytest.raises(RunRefused):
        later.start(["Game B"], demo=False, confirmed=True)
    later.stop()
    deadline = time.monotonic() + 10
    while later.state()["state"] == "running" and time.monotonic() < deadline:
        time.sleep(0.1)
    assert later.state()["state"] == "finished"


def test_with_no_run_yet_the_state_is_idle(tmp_path):
    """S5.2.1: before the first Start."""
    manager = RunManager(write_games(tmp_path, ["Game A"]), tmp_path / "runs", RECORD, environ=KEY)
    assert manager.state() == {"state": "idle", "folder": None, "report": None}
