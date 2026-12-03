"""Tests for bringing a launched game's window to the front (launcher.bring_to_front),
so it takes the controller's input though Start was clicked in the browser.

The stand-in game and a second stand-in window are real windows. Built for S5.2.2.
"""

import ctypes
import json
import sys
import uuid
from pathlib import Path

import pytest

from game_smoke_tester import launcher
from game_smoke_tester.config import GameConfig
from game_smoke_tester.launcher import bring_to_front, close, launch
from game_smoke_tester.run import main
from tests.run_helpers import FakeDecider, run_folders, write_config
from tests.tagged import end_tagged

STAND_IN_GAME = Path(__file__).parent / "stand_in_game.py"
user32 = ctypes.WinDLL("user32")
user32.GetForegroundWindow.restype = ctypes.c_void_p


@pytest.fixture
def tag():
    value = uuid.uuid4().hex
    yield value
    end_tagged(value)


def stand_in(name: str, tag: str, *options: str) -> GameConfig:
    return GameConfig(
        name, None, [sys.executable, str(STAND_IN_GAME), *options, "--tag", tag], None
    )


def foreground() -> int:
    return user32.GetForegroundWindow() or 0


def test_a_launched_game_ends_up_in_front_of_another_window(tag):
    """S5.2.2 AC1"""
    other = launch(stand_in("Another window", tag))
    try:
        assert bring_to_front(other.hwnd), "couldn't put the other window in front first"
        assert foreground() == other.hwnd
        game = launch(stand_in("Stand-in game", tag, "--window-delay", "1"))
        try:
            assert game.in_front
            assert foreground() == game.hwnd
        finally:
            close(game)
    finally:
        close(other)


def test_a_window_that_is_gone_is_not_in_front():
    """S5.2.2 (edge): a window handle that no longer exists."""
    assert bring_to_front(0) is False


def test_a_game_left_behind_another_window_is_noted_in_the_run_log(tmp_path, tag, monkeypatch):
    """S5.2.2: when Windows won't bring the game to the front, the run log says to click
    it (the live feed shows notes), and the run carries on."""
    monkeypatch.setenv("GEMINI_API_KEY", "AIza-test-key-not-real-246")
    monkeypatch.setattr(launcher, "bring_to_front", lambda hwnd: False)
    runs = tmp_path / "runs"
    main([str(write_config(tmp_path, tag))], make_decider=FakeDecider, runs_dir=runs)
    [run_folder] = run_folders(runs)
    lines = [
        json.loads(line)
        for line in (run_folder / "1-stand-in-game" / "run_log.jsonl")
        .read_text("utf-8")
        .splitlines()
    ]
    notes = [line["text"] for line in lines if line["type"] == "note"]
    assert (
        "The game isn't in front: click its window, or the controller's input may go elsewhere"
        in notes
    )
    assert lines[-1]["outcome"] == "played"
