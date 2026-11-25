"""Tests for game_smoke_tester.frame_rate: frame times (S2.2.1) and their summary (S2.2.2).

The S2.2.1 integration tests run the real PresentMon on the stand-in game
drawn through Direct3D (`--direct3d`; pygame's default drawing isn't seen by
PresentMon). They need PresentMon on PATH and the owner in Performance Log
Users; without either, they fail and say which. The CSV-reading tests use
small hand-written files in PresentMon's format.
"""

import sys
import time
import uuid
from pathlib import Path

import pytest

from game_smoke_tester import frame_rate
from game_smoke_tester.config import GameConfig
from game_smoke_tester.frame_rate import Frame, FrameTimeRecorder, read_frames
from game_smoke_tester.launcher import close, launch
from tests.tagged import end_tagged

STAND_IN_GAME = Path(__file__).parent / "stand_in_game.py"
STAND_IN_FPS = 60


@pytest.fixture
def direct3d_game():
    tag = uuid.uuid4().hex
    config = GameConfig(
        name="Stand-in game",
        app_id=None,
        command=[sys.executable, str(STAND_IN_GAME), "--direct3d", "--tag", tag],
        process=None,
    )
    launched = launch(config, timeout_s=30)
    yield launched
    close(launched, timeout_s=5)
    end_tagged(tag)


# --- S2.2.1 AC1: the stand-in at a known rate, captured for 10 s, averages within 5% ---


def test_ten_seconds_of_the_stand_in_at_60_fps_average_within_5_percent(direct3d_game, tmp_path):
    """S2.2.1 AC1 (also: the first frame lands inside the session, on its clock)"""
    started = time.monotonic()
    with FrameTimeRecorder(direct3d_game.pid, tmp_path, started) as recorder:
        time.sleep(10)
        frames = recorder.stop()
        session_s = time.monotonic() - started

    assert recorder.not_recorded is None, (
        f"PresentMon didn't record: {recorder.not_recorded}. It must be on PATH "
        "(winget install Intel.PresentMon.Console) and the user in Performance Log Users."
    )
    assert (tmp_path / frame_rate.FRAME_TIMES_FILE).exists()
    assert 0 <= frames[0].at_s <= session_s
    average = 1000 / (sum(frame.frame_ms for frame in frames) / len(frames))
    assert abs(average - STAND_IN_FPS) <= STAND_IN_FPS * 0.05, average


# --- S2.2.1 AC2: the tool missing or failing to start: the session carries on, and why ---


def test_presentmon_missing_says_not_found_and_records_nothing(monkeypatch, tmp_path):
    """S2.2.1 AC2 (the tool is missing)"""
    monkeypatch.setattr(frame_rate, "PRESENTMON", str(tmp_path / "no_such_presentmon.exe"))

    with FrameTimeRecorder(1234, tmp_path, time.monotonic()) as recorder:
        frames = recorder.stop()

    assert frames == []
    assert "PresentMon not found" in recorder.not_recorded
    assert "winget install Intel.PresentMon.Console" in recorder.not_recorded


def test_presentmon_failing_to_start_gives_its_reason(monkeypatch, tmp_path):
    """S2.2.1 AC2 (the tool fails: Python stands in for it, and rejects PresentMon's options)"""
    monkeypatch.setattr(frame_rate, "PRESENTMON", sys.executable)

    with FrameTimeRecorder(1234, tmp_path, time.monotonic()) as recorder:
        time.sleep(1)  # long enough for it to fail
        frames = recorder.stop()

    assert frames == []
    assert recorder.not_recorded.startswith("PresentMon stopped early (exit code 2)")


def test_no_frames_from_the_process_says_so(direct3d_game, tmp_path):
    """S2.2.1 AC2 (edge: PresentMon runs, but the process presents nothing: a wrong process ID)"""
    with FrameTimeRecorder(direct3d_game.pid + 1, tmp_path, time.monotonic()) as recorder:
        time.sleep(2)
        frames = recorder.stop()

    assert frames == []
    assert recorder.not_recorded == "no frames from the game's process"


def test_stop_is_idempotent_and_leaves_no_presentmon_running(direct3d_game, tmp_path):
    """S2.2.1 AC1 (edge: stop() then __exit__; PresentMon has exited)"""
    with FrameTimeRecorder(direct3d_game.pid, tmp_path, time.monotonic()) as recorder:
        time.sleep(2)
        first = recorder.stop()
        second = recorder.stop()

    assert first and second == first
    assert recorder.exit_code is not None


# --- S2.2.1: reading PresentMon's CSV ---

CSV_HEADER = "﻿Application,ProcessID,MsBetweenPresents,CPUStartQPCTimeInMs\n"


def write_csv(path: Path, rows: list[tuple[str, str]]) -> Path:
    """A frame_times.csv in PresentMon's format (with its BOM), rows as (ms_between, qpc_ms)."""
    lines = "".join(f"game.exe,1234,{ms},{qpc}\n" for ms, qpc in rows)
    path.write_text(CSV_HEADER + lines, encoding="utf-8")
    return path


def test_read_frames_skips_the_first_row_and_puts_frames_on_session_time(tmp_path):
    """S2.2.1 AC1 (the CSV: BOM, first row skipped, QPC ms to session seconds)"""
    csv = write_csv(tmp_path / "f.csv", [("0", "10000.0"), ("16.5", "10500"), ("17", "10750")])

    frames = read_frames(csv, started=9.0, stopped=12.0)

    assert frames == [Frame(at_s=1.5, frame_ms=16.5), Frame(at_s=1.75, frame_ms=17.0)]


def test_read_frames_drops_frames_outside_the_session_and_unreadable_values(tmp_path):
    """S2.2.1 AC1 (edge: frames before the start or after the stop; NA values)"""
    rows = [("0", "8000"), ("16", "8999"), ("16", "9500"), ("NA", "9516"), ("16", "12100")]
    csv = write_csv(tmp_path / "f.csv", rows)

    frames = read_frames(csv, started=9.0, stopped=12.0)

    assert frames == [Frame(at_s=0.5, frame_ms=16.0)]


def test_read_frames_of_an_empty_csv_is_no_frames(tmp_path):
    """S2.2.1 AC1 (edge: the header and nothing else)"""
    csv = write_csv(tmp_path / "f.csv", [])

    assert read_frames(csv, started=0.0, stopped=10.0) == []
