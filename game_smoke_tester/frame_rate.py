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
the user in Performance Log Users (or admin rights) to trace.
Decisions 2026-11-25 (frame times; FPS numbers); design docs/design/F2.2.md.

Built for S2.2.1.
"""

import csv
import logging
import shutil
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

PRESENTMON = "presentmon"  # on PATH from winget (Intel.PresentMon.Console)
INSTALL_HINT = "install it with `winget install Intel.PresentMon.Console`"
SESSION_NAME = "game_smoke_tester"  # one trace session, reused: a killed run's is cleared
FRAME_TIMES_FILE = "frame_times.csv"
OUTPUT_FILE = "presentmon.log"
STOP_WAIT_S = 5  # Ctrl+Break ended it in 0.1 s in the spike (2026-11-25)
TIME_COLUMN = "CPUStartQPCTimeInMs"  # with --qpc_time_ms: QueryPerformanceCounter in ms
FRAME_TIME_COLUMN = "MsBetweenPresents"  # time since the process's previous frame
NO_FRAMES = "no frames from the game's process"

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Frame:
    """One presented frame."""

    at_s: float  # the frame's start, in session time (the video's clock)
    frame_ms: float  # time since the previous frame (MsBetweenPresents)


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
    ("NA"). Raises OSError, KeyError (a missing column) or csv.Error.
    """
    frames = []
    with path.open(encoding="utf-8-sig", newline="") as file:  # PresentMon writes a BOM
        rows = csv.DictReader(file)
        next(rows, None)
        for row in rows:
            try:
                at_s = float(row[TIME_COLUMN]) / 1000 - started
                frame_ms = float(row[FRAME_TIME_COLUMN])
            except ValueError:
                continue
            if 0 <= at_s <= stopped - started:
                frames.append(Frame(at_s=at_s, frame_ms=frame_ms))
    return frames
