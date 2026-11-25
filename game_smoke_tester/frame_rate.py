"""Frame times: record every frame a game presents, and turn them into FPS numbers.

The run command (run.py) wraps each game's session in a FrameTimeRecorder,
started right after the video (recorder.py) on the game's own process ID
(launcher.py). It runs Intel's PresentMon console tool, which writes one CSV
row per frame the process presents through Direct3D and the like (not GDI)
to frame_times.csv in the game's folder. Its output goes to presentmon.log
beside it. Frame times are stamped with QueryPerformanceCounter, the clock
time.monotonic() uses on Windows, so a frame at at_s is at at_s in the video.

If PresentMon is missing, fails, or sees no frames, the session runs on and
not_recorded says why ("FPS not recorded" in the report). PresentMon needs
the user in Performance Log Users (or admin rights) to trace. It runs in a
kill-on-close job (launcher.Job), so it doesn't outlive a tester that's
killed outright (S1.5.3).

summarise() turns the frames into FPS for every whole second of the session
(the report's chart) and, for the play period only, the average, 1% low,
stutters and frame drops, so loading screens don't raise warnings.
Decisions 2026-11-25 (frame times; FPS numbers); design docs/design/F2.2.md.

Built for S2.2.1; summarise() for S2.2.2; PresentMon's job for S1.5.3.
"""

import csv
import logging
import math
import shutil
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from game_smoke_tester.launcher import Job

PRESENTMON = "presentmon"  # on PATH from winget (Intel.PresentMon.Console)
INSTALL_HINT = "install it with `winget install Intel.PresentMon.Console`"
SESSION_NAME = "game_smoke_tester"  # one trace session, reused: a killed run's is cleared
FRAME_TIMES_FILE = "frame_times.csv"
OUTPUT_FILE = "presentmon.log"
STOP_WAIT_S = 5  # Ctrl+Break ended it in 0.1 s in the spike (2026-11-25)
TIME_COLUMN = "CPUStartQPCTimeInMs"  # with --qpc_time_ms: QueryPerformanceCounter in ms
FRAME_TIME_COLUMN = "MsBetweenPresents"  # time since the process's previous frame
NO_FRAMES = "no frames from the game's process"
FPS_FLOOR = 30  # a play second under this is a frame drop (S2.2.2 AC2; the report's dashed line)
STUTTER_MS = 50  # a play frame longer than this is a stutter (S2.2.2 AC3)
MIN_PLAY_MS = 1000  # less play-period frame time than this is "not enough data" (S2.2.2 AC4)

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Frame:
    """One presented frame."""

    at_s: float  # the frame's start, in session time (the video's clock)
    frame_ms: float  # time since the previous frame (MsBetweenPresents)


@dataclass(frozen=True)
class FpsSummary:
    """Frame times turned into numbers: what the run log gets."""

    seconds: list[dict]  # the fps lines, whole session: {"at_s", "fps", "worst_frame_ms"}
    summary: dict | None  # play period: {"average", "low_1pct", "stutters"}; None if not enough
    not_enough_data: str | None  # why there's no summary
    issues: list[tuple[float, str, dict]]  # (at_s, kind, detail), in time order


class FrameTimeRecorder:
    """PresentMon on one process, from __enter__ until stop() or __exit__. Never raises on start.

    pid is the process that presents the game's frames (the window's owner);
    folder gets frame_times.csv and presentmon.log; started is the
    time.monotonic() value session time counts from.
    """

    def __init__(self, pid: int, folder: Path, started: float):
        self.pid = pid
        self.folder = Path(folder)
        self.started = started
        self.not_recorded: str | None = None  # why there are no frame times; None while recording
        self.exit_code: int | None = None  # PresentMon's, once it has exited
        self.job: Job | None = None  # ends PresentMon if the tester dies (S1.5.3)
        self._process: subprocess.Popen | None = None
        self._output = None
        self._frames: list[Frame] | None = None

    def __enter__(self) -> FrameTimeRecorder:
        executable = shutil.which(PRESENTMON)
        if executable is None:
            return self._without_frames(f"PresentMon not found: {INSTALL_HINT}")
        self._executable = executable
        self._output = open(self.folder / OUTPUT_FILE, "w", encoding="utf-8")  # noqa: SIM115
        command = [
            executable,
            "--process_id", str(self.pid),
            "--output_file", str(self.folder / FRAME_TIMES_FILE),
            "--session_name", SESSION_NAME,
            "--stop_existing_session",
            "--qpc_time_ms",
            "--no_console_stats",
        ]  # fmt: skip
        try:
            # Its own process group, so stop() can send it Ctrl+Break without hitting us.
            self._process = subprocess.Popen(
                command,
                stdout=self._output,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
            )
        except OSError as error:
            self._output.close()
            return self._without_frames(f"couldn't start PresentMon: {error}")
        self.job = Job()
        self.job.add(self._process.pid)  # a refusal is logged; PresentMon still runs
        log.info("Recording frame times of process %d with PresentMon", self.pid)
        return self

    def __exit__(self, *exc) -> None:
        self.stop()

    def stop(self) -> list[Frame]:
        """Stop PresentMon and return the session's frames; [] and not_recorded if none.

        Idempotent: later calls return the same frames.
        """
        if self._frames is not None:
            return self._frames
        self._frames = []
        if self._process is None:
            return self._frames
        stopped = time.monotonic()
        exited_early = self._process.poll() is not None
        if not exited_early:
            self._end_presentmon()
        self.exit_code = self._process.returncode
        self.job.close()
        self._output.close()
        if exited_early:
            output = (self.folder / OUTPUT_FILE).read_text(encoding="utf-8", errors="replace")
            reason = first_error(output)
            self._without_frames(f"PresentMon stopped early (exit code {self.exit_code}): {reason}")
            return self._frames
        path = self.folder / FRAME_TIMES_FILE
        if not path.exists():  # PresentMon writes no CSV when it sees no frames
            self._without_frames(NO_FRAMES)
            return self._frames
        try:
            frames = read_frames(path, self.started, stopped)
        except (OSError, KeyError, csv.Error) as error:
            log.exception("Couldn't read %s", path)
            self._without_frames(f"couldn't read {FRAME_TIMES_FILE}: {error!r}")
            return self._frames
        if not frames:
            self._without_frames(NO_FRAMES)
            return self._frames
        self._frames = frames
        log.info("Frame times: %d frames recorded", len(frames))
        return self._frames

    def _end_presentmon(self) -> None:
        """Ctrl+Break, which makes PresentMon finish its CSV; kill it if that fails."""
        try:
            self._process.send_signal(signal.CTRL_BREAK_EVENT)
            self._process.wait(timeout=STOP_WAIT_S)
            return
        except (OSError, subprocess.TimeoutExpired) as error:
            log.warning("PresentMon didn't stop on Ctrl+Break (%r): ending it", error)
        self._process.kill()
        self._process.wait()
        # A killed PresentMon leaves its trace session running: end it.
        subprocess.run(
            [self._executable, "--terminate_existing_session", "--session_name", SESSION_NAME],
            capture_output=True,
            timeout=STOP_WAIT_S * 2,
            check=False,
        )

    def _without_frames(self, reason: str) -> FrameTimeRecorder:
        self.not_recorded = reason
        log.warning("FPS not recorded: %s", reason)
        return self


def first_error(output: str) -> str:
    """The line of a tool's output that says what went wrong.

    PresentMon's own errors start with "error"; otherwise the first line that
    isn't its usual elevation warning (or that warning's indented lines).
    """
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    for line in lines:
        if line.lower().startswith("error"):
            return line
    for raw in output.splitlines():
        if raw.strip() and not raw.startswith((" ", "warning:")):
            return raw.strip()
    return "no output"


def read_frames(path: Path, started: float, stopped: float) -> list[Frame]:
    """The frames in PresentMon's CSV at path that fall in the session, in session time.

    started and stopped are time.monotonic() values. The first row is skipped
    (it has no previous frame), and so are rows whose values aren't numbers
    ("NA") or are missing (a last row cut off when PresentMon was killed).
    Raises OSError, KeyError (a missing column) or csv.Error.
    """
    frames = []
    with path.open(encoding="utf-8-sig", newline="") as file:  # PresentMon writes a BOM
        rows = csv.DictReader(file)
        next(rows, None)
        for row in rows:
            try:
                at_s = float(row[TIME_COLUMN]) / 1000 - started
                frame_ms = float(row[FRAME_TIME_COLUMN])
            except ValueError, TypeError:  # "NA", or a row cut off by a killed PresentMon
                continue
            if 0 <= at_s <= stopped - started:
                frames.append(Frame(at_s=at_s, frame_ms=frame_ms))
    return frames


def summarise(frames: list[Frame], play_from_s: float | None, play_to_s: float) -> FpsSummary:
    """FPS per second for the whole session, and the play period's numbers and issues.

    frames are in time order. The play period is play_from_s to play_to_s in
    session seconds; play_from_s is None if gameplay wasn't reached. With
    no play period, or less than 1 s of frame time in it, summary is None
    and not_enough_data says why; the seconds are still there for the chart.
    """
    seconds = fps_per_second(frames)
    if play_from_s is None:
        return FpsSummary(seconds, None, "not enough data: gameplay not reached", [])
    play = [frame for frame in frames if play_from_s <= frame.at_s <= play_to_s]
    if not play:
        return FpsSummary(seconds, None, "not enough data: no frame times in the play period", [])
    frame_times_ms = [frame.frame_ms for frame in play]
    if sum(frame_times_ms) < MIN_PLAY_MS:
        reason = "not enough data: less than 1 s of frame times in the play period"
        return FpsSummary(seconds, None, reason, [])

    mean_ms = sum(frame_times_ms) / len(frame_times_ms)
    # Nearest rank: the ceil(0.99 n)-th smallest frame time.
    p99_ms = sorted(frame_times_ms)[math.ceil(0.99 * len(frame_times_ms)) - 1]
    stutters = [frame for frame in play if frame.frame_ms > STUTTER_MS]
    summary = {
        "average": round(1000 / mean_ms, 1),
        "low_1pct": round(1000 / p99_ms, 1),
        "stutters": len(stutters),
    }
    play_seconds = [line for line in seconds if play_from_s <= line["at_s"] <= play_to_s - 1]
    issues = frame_drop_issues(play_seconds) + stutter_issues(stutters)
    issues.sort(key=lambda issue: issue[0])  # stable: a drop comes before stutters at its time
    return FpsSummary(seconds, summary, None, issues)


def fps_per_second(frames: list[Frame]) -> list[dict]:
    """One line per whole second s fully inside the first and last frame: frames with
    s <= at_s < s + 1, and the longest of them (None if there are none)."""
    if not frames:
        return []
    by_second: dict[int, list[float]] = {}
    for frame in frames:
        by_second.setdefault(math.floor(frame.at_s), []).append(frame.frame_ms)
    lines = []
    for second in range(math.ceil(frames[0].at_s), math.floor(frames[-1].at_s)):
        times = by_second.get(second, [])
        worst = round(max(times), 1) if times else None
        lines.append({"at_s": float(second), "fps": len(times), "worst_frame_ms": worst})
    return lines


def frame_drop_issues(play_seconds: list[dict]) -> list[tuple[float, str, dict]]:
    """A frame_drop issue per run of back-to-back seconds under FPS_FLOOR, at its first second.

    play_seconds has a line for every whole second, so neighbours are back to back.
    """
    issues = []
    run: list[dict] = []
    for line in [*play_seconds, None]:  # None ends the last run
        if line is not None and line["fps"] < FPS_FLOOR:
            run.append(line)
        elif run:
            issues.append(frame_drop(run))
            run = []
    return issues


def frame_drop(run: list[dict]) -> tuple[float, str, dict]:
    lowest = min(line["fps"] for line in run)
    return (run[0]["at_s"], "frame_drop", {"duration_s": len(run), "lowest_fps": lowest})


def stutter_issues(stutters: list[Frame]) -> list[tuple[float, str, dict]]:
    """One stutter issue per whole second with stutters, at the first one's time."""
    by_second: dict[int, list[Frame]] = {}
    for frame in stutters:
        by_second.setdefault(math.floor(frame.at_s), []).append(frame)
    return [
        (
            frames[0].at_s,
            "stutter",
            {"count": len(frames), "worst_frame_ms": round(max(f.frame_ms for f in frames), 1)},
        )
        for frames in by_second.values()
    ]
