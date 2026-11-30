"""Tests for game_smoke_tester.frame_rate: frame times (S2.2.1) and their summary (S2.2.2).

The S2.2.1 integration tests run the real PresentMon on the stand-in game
drawn through Direct3D (`--direct3d`; pygame's default drawing isn't seen by
PresentMon). They need PresentMon on PATH and the owner in Performance Log
Users; without either, they fail and say which. The CSV-reading tests use
small hand-written files in PresentMon's format. trace_sessions() retries a
failed logman listing (B7).
"""

import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

from game_smoke_tester import frame_rate
from game_smoke_tester.config import GameConfig
from game_smoke_tester.frame_rate import Frame, FrameTimeRecorder, read_frames, summarise
from game_smoke_tester.launcher import close, launch
from tests.run_helpers import show_frame_log
from tests.tagged import end_tagged

STAND_IN_GAME = Path(__file__).parent / "stand_in_game.py"
STAND_IN_FPS = 60


@pytest.fixture
def direct3d_game(tmp_path_factory):
    tag = uuid.uuid4().hex
    frame_log = tmp_path_factory.mktemp("stand-in") / "frames.log"  # B12's diagnostic
    command = [sys.executable, str(STAND_IN_GAME), "--direct3d", "--frame-log", str(frame_log)]
    config = GameConfig(
        name="Stand-in game", app_id=None, command=[*command, "--tag", tag], process=None
    )
    launched = launch(config, timeout_s=30)
    yield launched
    close(launched, timeout_s=5)
    end_tagged(tag)
    show_frame_log(frame_log)  # shown only if the test failed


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


def trace_sessions(attempts: int = 3, pause_s: float = 0.5) -> str:
    """The running event trace sessions, as logman lists them.

    logman's listing sometimes fails with a WMI error, seemingly while another
    trace session is ending (B7, seen in a full suite run); a failed listing
    names no sessions, so it's tried again, and raises if it never works.
    """
    for attempt in range(attempts):
        listing = subprocess.run(["logman", "query", "-ets"], capture_output=True, text=True)
        if listing.returncode == 0 and "Error:" not in listing.stdout:
            return listing.stdout
        if attempt < attempts - 1:
            time.sleep(pause_s)
    raise RuntimeError(f"logman couldn't list the trace sessions: {listing.stdout.strip()}")


LOGMAN_FAILED = (
    "\nData Collector Set                      Type                          Status\n"
    "-------------------------------------------------------------------------------\n\n"
    "Error:\nThe GUID passed was not recognized as valid by a WMI data provider.\n"
)
LOGMAN_LISTING = (
    "\nData Collector Set                      Type                          Status\n"
    "-------------------------------------------------------------------------------\n"
    "game_smoke_tester                       Trace                         Running\n\n"
    "The command completed successfully.\n"
)


def fake_logman(monkeypatch, replies: list[tuple[int, str]]) -> list[list[str]]:
    """Make subprocess.run answer with each (exit code, output) in turn; returns the calls."""
    calls: list[list[str]] = []

    def run(args, **kwargs):
        calls.append(args)
        code, out = replies[min(len(calls), len(replies)) - 1]
        return subprocess.CompletedProcess(args, code, stdout=out, stderr="")

    monkeypatch.setattr(subprocess, "run", run)
    return calls


def test_trace_sessions_retries_a_failed_logman_listing(monkeypatch):
    """B7 (logman's listing sometimes fails with a WMI error while a session ends; the
    test read the failed listing as "no session")"""
    calls = fake_logman(monkeypatch, [(-2144337918, LOGMAN_FAILED), (0, LOGMAN_LISTING)])

    assert frame_rate.SESSION_NAME in trace_sessions()
    assert len(calls) == 2


def test_trace_sessions_fails_loudly_when_logman_keeps_failing(monkeypatch):
    """B7 (edge: a listing that never works must not pass for "no session running")"""
    fake_logman(monkeypatch, [(-2144337918, LOGMAN_FAILED)])

    with pytest.raises(RuntimeError, match="logman"):
        trace_sessions()


def test_presentmon_ignoring_ctrl_break_is_killed_and_its_trace_session_ended(
    direct3d_game, tmp_path
):
    """S2.2.1 AC2 (edge: PresentMon won't stop; no trace session is left running)"""
    with FrameTimeRecorder(direct3d_game.pid, tmp_path, time.monotonic()) as recorder:
        time.sleep(2)
        assert frame_rate.SESSION_NAME in trace_sessions()

        def no_console(sig):
            raise OSError("no console to send Ctrl+Break through")

        recorder._process.send_signal = no_console
        recorder.stop()

    assert recorder.exit_code is not None
    assert frame_rate.SESSION_NAME not in trace_sessions()


def test_first_error_picks_presentmons_error_line():
    """S2.2.1 AC2 (the reason: PresentMon's own error line, as it printed it)"""
    output = (
        "warning: PresentMon requires elevated privilege in order to query processes that are\r\n"
        "         short-running or started on another account.\r\n"
        "error: unrecognized option '--bogus_option'.\r\nPresentMon 2.6.0\r\n"
    )

    assert frame_rate.first_error(output) == "error: unrecognized option '--bogus_option'."


def test_first_error_without_an_error_line_skips_the_elevation_warning():
    """S2.2.1 AC2 (another tool's message; and no output at all)"""
    output = "warning: PresentMon requires elevated privilege\n         more warning\nusage: x\n"

    assert frame_rate.first_error(output) == "usage: x"
    assert frame_rate.first_error("") == "no output"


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


# --- S2.2.2: summarising frame times (hand-made frames, values worked out by hand) ---


def frames_from(frame_times_ms: list[float], start_s: float = 0.0) -> list[Frame]:
    """Frames back to back: each starts frame_ms after the one before."""
    frames, at_s = [], start_s
    for frame_ms in frame_times_ms:
        at_s += frame_ms / 1000
        frames.append(Frame(at_s=at_s, frame_ms=frame_ms))
    return frames


def second_of(second: int, fps: int) -> list[Frame]:
    """fps frames spread evenly over [second, second + 1)."""
    return [Frame(at_s=second + i / fps, frame_ms=1000 / fps) for i in range(fps)]


def seconds_at(fps_per_second: list[int]) -> list[Frame]:
    """Whole seconds at the given FPS from 0, plus a closing frame so the last is complete."""
    frames = [frame for s, fps in enumerate(fps_per_second) for frame in second_of(s, fps)]
    return [*frames, Frame(at_s=float(len(fps_per_second)), frame_ms=1000 / fps_per_second[-1])]


# --- S2.2.2 AC1: average, 1% low and FPS per second match hand-computed values ---


def test_fps_per_second_counts_frames_and_their_worst_time_in_each_whole_second():
    """S2.2.2 AC1 (FPS per second; seconds only between the first and last frame)"""
    frames = [
        Frame(0.0, 250), Frame(0.25, 250), Frame(0.5, 250), Frame(0.75, 250),
        Frame(1.0, 250), Frame(1.5, 500), Frame(1.75, 250),
        Frame(2.0, 250), Frame(2.25, 250), Frame(2.5, 250), Frame(2.75, 250),
        Frame(3.0, 250),
    ]  # fmt: skip

    result = summarise(frames, play_from_s=0.0, play_to_s=3.0)

    assert result.seconds == [
        {"at_s": 0.0, "fps": 4, "worst_frame_ms": 250.0},
        {"at_s": 1.0, "fps": 3, "worst_frame_ms": 500.0},
        {"at_s": 2.0, "fps": 4, "worst_frame_ms": 250.0},
    ]
    # 12 frames, 3250 ms: 1000 / 270.83 = 3.7; nearest rank ceil(0.99 * 12) = 12th: 500 ms
    assert result.summary["average"] == 3.7
    assert result.summary["low_1pct"] == 2.0


def test_average_and_1_percent_low_use_only_the_play_period():
    """S2.2.2 AC1 (average and nearest-rank 1% low; loading frames before play left out)"""
    loading = [100] * 20  # 10 FPS, ending at 2.0 s
    play = [10] * 49 + [40, 40] + [10] * 49  # 100 frames, 1060 ms
    frames = frames_from(loading + play)

    result = summarise(frames, play_from_s=2.005, play_to_s=10.0)

    # mean 10.6 ms: 1000 / 10.6 = 94.3; ceil(0.99 * 100) = 99th smallest is 40 ms: 25.0
    assert result.summary == {"average": 94.3, "low_1pct": 25.0, "stutters": 0}
    assert result.not_enough_data is None


# --- S2.2.2 AC2: seconds under the floor are frame drops; back-to-back ones merge ---


def test_seconds_under_30_fps_are_frame_drops_and_back_to_back_ones_merge():
    """S2.2.2 AC2"""
    frames = seconds_at([60, 60, 20, 25, 60, 10, 60])

    result = summarise(frames, play_from_s=0.0, play_to_s=7.0)

    assert [line["fps"] for line in result.seconds] == [60, 60, 20, 25, 60, 10, 60]
    drops = [issue for issue in result.issues if issue[1] == "frame_drop"]
    assert drops == [
        (2.0, "frame_drop", {"duration_s": 2, "lowest_fps": 20}),
        (5.0, "frame_drop", {"duration_s": 1, "lowest_fps": 10}),
    ]


def test_exactly_30_fps_is_not_a_frame_drop():
    """S2.2.2 AC2 (edge: the floor itself; "under" 30)"""
    result = summarise(seconds_at([30, 29, 30]), play_from_s=0.0, play_to_s=3.0)

    assert result.issues == [(1.0, "frame_drop", {"duration_s": 1, "lowest_fps": 29})]


def test_a_slow_second_before_the_play_period_is_charted_but_not_a_frame_drop():
    """S2.2.2 AC2 (edge: loading screens don't raise warnings, decisions 2026-11-25)"""
    result = summarise(seconds_at([10, 60, 60]), play_from_s=1.0, play_to_s=3.0)

    assert result.seconds[0] == {"at_s": 0.0, "fps": 10, "worst_frame_ms": 100.0}
    assert result.issues == []


# --- S2.2.2 AC3: frames over 50 ms are stutters; those in the same second are one issue ---


def test_stutters_are_counted_and_grouped_into_one_issue_per_second():
    """S2.2.2 AC3 (a 50 ms frame is not a stutter: "over" 50)"""
    times = [16] * 60 + [80, 120] + [16] * 50 + [60] + [16] * 30 + [50] + [16] * 39
    # stutters at 1.04 s (80 ms) and 1.16 s (120 ms), then 2.02 s (60 ms)

    result = summarise(frames_from(times), play_from_s=0.0, play_to_s=10.0)

    assert result.summary["stutters"] == 3
    stutters = [issue for issue in result.issues if issue[1] == "stutter"]
    assert [(round(at_s, 3), kind, detail) for at_s, kind, detail in stutters] == [
        (1.04, "stutter", {"count": 2, "worst_frame_ms": 120.0}),
        (2.02, "stutter", {"count": 1, "worst_frame_ms": 60.0}),
    ]


def test_issues_come_in_time_order():
    """S2.2.2 AC2 and AC3 (a second with both a drop and stutters)"""
    result = summarise(seconds_at([60, 10, 60]), play_from_s=0.0, play_to_s=3.0)

    assert [(at_s, kind) for at_s, kind, _ in result.issues] == [
        (1.0, "frame_drop"),
        (1.0, "stutter"),
    ]


# --- S2.2.2 AC4: no frame times, or less than 1 s of them: "not enough data" ---


def test_no_frame_times_is_not_enough_data():
    """S2.2.2 AC4 (no frames)"""
    result = summarise([], play_from_s=0.0, play_to_s=10.0)

    assert result.summary is None
    assert result.not_enough_data == "not enough data: no frame times in the play period"
    assert result.seconds == [] and result.issues == []


def test_less_than_a_second_of_frame_times_is_not_enough_data():
    """S2.2.2 AC4 (0.5 s of frames)"""
    result = summarise(frames_from([10] * 50), play_from_s=0.0, play_to_s=10.0)

    assert result.summary is None
    assert result.not_enough_data == (
        "not enough data: less than 1 s of frame times in the play period"
    )


def test_without_gameplay_the_session_is_charted_but_not_judged():
    """S2.2.2 AC4 (edge: gameplay never reached, so there's no play period)"""
    result = summarise(seconds_at([10, 10, 10]), play_from_s=None, play_to_s=3.0)

    assert result.summary is None
    assert result.not_enough_data == "not enough data: gameplay not reached"
    assert len(result.seconds) == 3 and result.issues == []


def test_ten_minutes_at_240_fps_summarises_correctly():
    """S2.2.2 AC1 (the largest realistic input: 144,000 frames)"""
    frames = [Frame(at_s=i / 240, frame_ms=1000 / 240) for i in range(240 * 600)]

    result = summarise(frames, play_from_s=0.0, play_to_s=600.0)

    assert result.summary == {"average": 240.0, "low_1pct": 240.0, "stutters": 0}
    assert len(result.seconds) == 599 and result.issues == []


def test_read_frames_skips_a_last_row_cut_off_when_presentmon_was_killed(tmp_path):
    """S2.2.1 AC2 (edge: a killed PresentMon leaves a partial last row)"""
    csv = write_csv(tmp_path / "f.csv", [("0", "9000"), ("16", "9500")])
    with csv.open("a", encoding="utf-8") as file:
        file.write("game.exe,1234\n")

    assert read_frames(csv, started=9.0, stopped=12.0) == [Frame(at_s=0.5, frame_ms=16.0)]


# --- S1.5.3: PresentMon doesn't outlive a tester that's killed outright ---


def test_presentmon_ends_when_its_job_closes_as_when_the_tester_dies(direct3d_game, tmp_path):
    """S1.5.3 AC1 (the frame-time tool too: Windows closes the job when the tester dies)"""
    import psutil

    recorder = FrameTimeRecorder(direct3d_game.pid, tmp_path, time.monotonic()).__enter__()
    try:
        presentmon = psutil.Process(recorder._process.pid)
        assert recorder.job is not None, "PresentMon isn't in a kill-on-close job"

        recorder.job.close()

        presentmon.wait(timeout=5)  # raises psutil.TimeoutExpired if it's still running
    finally:
        recorder.stop()
        subprocess.run(
            ["presentmon", "--terminate_existing_session", "--session_name", "game_smoke_tester"],
            capture_output=True,
            timeout=10,
        )


# --- B12: the stand-in's frame log, to tell its frames stopping from PresentMon missing them ---


def test_the_stand_in_logs_the_frames_it_flips_each_second(tmp_path):
    """B12 (diagnostic: about 60 flips in each whole second of a Direct3D stand-in)"""
    tag = uuid.uuid4().hex
    frame_log = tmp_path / "frames.log"
    command = [sys.executable, str(STAND_IN_GAME), "--direct3d", "--frame-log", str(frame_log)]
    config = GameConfig(
        name="Stand-in game", app_id=None, command=[*command, "--tag", tag], process=None
    )
    launched = launch(config, timeout_s=30)
    try:
        time.sleep(3.5)
    finally:
        close(launched, timeout_s=5)
        end_tagged(tag)

    lines = [line.split() for line in frame_log.read_text(encoding="utf-8").splitlines()]
    assert len(lines) >= 3, lines
    for number, (second, flips, slowest_ms) in enumerate(lines[:3]):
        assert int(second) == number
        assert abs(int(flips) - STAND_IN_FPS) <= 6, lines
        assert float(slowest_ms) >= 0
