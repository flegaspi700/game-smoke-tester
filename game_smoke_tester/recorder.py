"""Record the game window to an MP4 while the agent plays.

The run command (run.py) wraps each game's session in a Recorder, on the
same WindowCapture the agent uses (capture.py). A writer thread wakes 30
times a second, takes the latest frame's content area, scales it to fit
1280 x 720, converts it to YUV 4:2:0 and pipes it to ffmpeg, which
encodes H.264 (on the NVIDIA GPU with its fastest preset if it can, else on
the CPU). Frames are repeated when needed so that video time is wall time
from `started`, the zero the run log's step times share. The MP4 is
fragmented, so a video cut short still plays. With no ffmpeg there's no
video: not_recorded says why and the session runs on. ffmpeg comes from the
imageio-ffmpeg package.

If ffmpeg takes frames slower than real time (a game keeping the GPU busy,
B5), the writer falls behind and the video runs late against the run log.
Each stretch more than LAG_LIMIT_S behind is kept as a VideoLag, which the
run command writes to the run log, so the report says so.
Decisions 2026-11-24 (video), 2026-11-25 (lighter video encoding); design
docs/design/F3.1.md.

Built for S3.1.1; 720p, the faster preset and the lag record for B5.
"""

import contextlib
import functools
import logging
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy

from game_smoke_tester.capture import NoFrame, WindowCapture

FPS = 30
MAX_SIZE = (1280, 720)  # B5: 1080p NVENC fell to ~11 fps with the game holding the GPU
KEYFRAME_EVERY_S = 2  # also how often the fragmented MP4 is flushed
STOP_WAIT_S = 15
LAG_LIMIT_S = 1.0  # behind more than this is video lag: F3.1's 1 s sync tolerance
ENCODER_OPTIONS = {
    "h264_nvenc": ["-preset", "p1", "-b:v", "4M"],  # B5: fastest preset; 4M is plenty at 720p
    "libx264": ["-preset", "ultrafast", "-crf", "26"],
}

log = logging.getLogger(__name__)


def find_ffmpeg() -> str:
    """The path of the ffmpeg bundled by imageio-ffmpeg. Raises if there isn't one."""
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


@functools.cache
def choose_encoder(ffmpeg: str) -> str:
    """h264_nvenc if it can actually encode on this PC (a one-frame trial), else libx264."""
    trial = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-f", "lavfi",
        "-i", "color=black:s=256x144:r=30", "-frames:v", "1",
        "-c:v", "h264_nvenc", "-f", "null", "-",
    ]  # fmt: skip
    try:
        ok = subprocess.run(trial, capture_output=True, timeout=20).returncode == 0
    except OSError, subprocess.TimeoutExpired:
        ok = False
    return "h264_nvenc" if ok else "libx264"


def video_size(width: int, height: int) -> tuple[int, int]:
    """(width, height) scaled to fit MAX_SIZE, never up, both even (H.264 needs that)."""
    scale = min(1.0, MAX_SIZE[0] / width, MAX_SIZE[1] / height)
    return max(2, int(width * scale) // 2 * 2), max(2, int(height * scale) // 2 * 2)


def to_yuv420(bgra: numpy.ndarray, size: tuple[int, int]) -> bytes:
    """One frame for ffmpeg's yuv420p input: scaled to size, then converted."""
    if (bgra.shape[1], bgra.shape[0]) != size:
        bgra = cv2.resize(bgra, size, interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(bgra, cv2.COLOR_BGRA2YUV_I420).tobytes()


@dataclass(frozen=True)
class VideoLag:
    """A stretch where the video ran late: from at_s, video time is behind real time."""

    at_s: float  # session time the video fell out of step (the frame then being written)
    duration_s: float
    max_behind_s: float


class Recorder:
    """Records capture's window to path while the with block runs. Never raises on start."""

    def __init__(self, capture: WindowCapture, path: Path, fps: int = FPS):
        self.capture = capture
        self.path = Path(path)
        self.fps = fps
        self.started: float | None = None  # time.monotonic() of the first frame
        self.not_recorded: str | None = None
        self.encoder: str | None = None
        self.frames_written = 0
        self._process: subprocess.Popen | None = None
        self._errors = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._lags: list[VideoLag] = []
        self._lag_from: float | None = None  # session time the open lag began
        self._lag_max = 0.0

    def __enter__(self) -> Recorder:
        try:
            ffmpeg = find_ffmpeg()
        except Exception as error:  # the package or its binary is missing
            return self._without_video(f"ffmpeg not found: {error}")
        first = self.capture.latest_content()
        if isinstance(first, NoFrame):
            return self._without_video(f"no frame to record: {first.reason}")
        self.size = video_size(first.shape[1], first.shape[0])
        encoder = choose_encoder(ffmpeg)
        self._errors = open(self.path.with_name("ffmpeg.log"), "w", encoding="utf-8")  # noqa: SIM115
        try:
            self._process = subprocess.Popen(
                self._command(ffmpeg, encoder), stdin=subprocess.PIPE, stderr=self._errors
            )
        except OSError as error:
            self._close_errors()
            return self._without_video(f"couldn't start ffmpeg: {error}")
        self.encoder = encoder
        self.started = time.monotonic()
        self._last = to_yuv420(first, self.size)
        self._thread = threading.Thread(target=self._write, name="recorder", daemon=True)
        self._thread.start()
        log.info("Recording %s at %dx%d with %s", self.path.name, *self.size, encoder)
        return self

    def __exit__(self, *exc) -> None:
        """Stop writing, let ffmpeg finish the file, and wait for it."""
        if self._process is None:
            return
        self._stop.set()
        self._thread.join()
        with contextlib.suppress(OSError):  # ffmpeg already gone
            self._process.stdin.close()
        try:
            self._process.wait(timeout=STOP_WAIT_S)
        except subprocess.TimeoutExpired:
            log.warning("ffmpeg didn't finish in %d s: ended it", STOP_WAIT_S)
            self._process.kill()
            self._process.wait()
        self._close_errors()

    def _command(self, ffmpeg: str, encoder: str) -> list[str]:
        width, height = self.size
        return [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{width}x{height}",
            "-r", str(self.fps), "-i", "-",
            "-c:v", encoder, *ENCODER_OPTIONS[encoder], "-pix_fmt", "yuv420p",
            "-g", str(self.fps * KEYFRAME_EVERY_S),
            "-movflags", "frag_keyframe+empty_moov+default_base_moof",
            str(self.path),
        ]  # fmt: skip

    def _write(self) -> None:
        """Pipe frames so the count always matches the time since `started`."""
        while not self._stop.is_set():
            content = self.capture.latest_content()
            if isinstance(content, NoFrame):
                if content.reason == "window closed":
                    break  # the video ends where the window did (S3.1.1 AC2)
            else:
                self._last = to_yuv420(content, self.size)
            now_s = time.monotonic() - self.started
            due = int(now_s * self.fps) + 1
            self._track_lag(now_s, (due - self.frames_written) / self.fps)
            try:
                while self.frames_written < due:
                    self._process.stdin.write(self._last)
                    self.frames_written += 1
            except OSError as error:  # ffmpeg died
                log.warning("Video stopped: ffmpeg's input closed (%s)", error)
                break
            next_frame_at = self.started + self.frames_written / self.fps
            time.sleep(max(0.0, next_frame_at - time.monotonic()))

    def _track_lag(self, now_s: float, behind_s: float) -> None:
        """Open, grow or close the current lag; the writer calls it before each catch-up."""
        if behind_s > LAG_LIMIT_S:
            if self._lag_from is None:
                self._lag_from, self._lag_max = now_s - behind_s, 0.0
                log.warning("Video is %.1f s behind: ffmpeg is slower than real time", behind_s)
            self._lag_max = max(self._lag_max, behind_s)
        elif self._lag_from is not None:
            self._lags.append(self._lag_until(now_s))
            self._lag_from = None

    def _lag_until(self, now_s: float) -> VideoLag:
        return VideoLag(
            at_s=self._lag_from,
            duration_s=round(now_s - self._lag_from, 1),
            max_behind_s=round(self._lag_max, 1),
        )

    def lags_so_far(self) -> list[VideoLag]:
        """The stretches the video ran late so far, one still going included (B5)."""
        lags = list(self._lags)
        if self._lag_from is not None and self.started is not None:
            lags.append(self._lag_until(time.monotonic() - self.started))
        return lags

    def _without_video(self, reason: str) -> Recorder:
        self.not_recorded = reason
        log.warning("No video: %s", reason)
        return self

    def _close_errors(self) -> None:
        """Close ffmpeg's error log, and delete it if ffmpeg had nothing to say."""
        if self._errors is None:
            return
        self._errors.close()
        errors = Path(self._errors.name)
        if errors.exists() and errors.stat().st_size == 0:
            errors.unlink()
