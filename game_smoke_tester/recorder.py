"""Record the game window to an MP4 while the agent plays.

The run command (run.py) wraps each game's session in a Recorder, on the
same WindowCapture the agent uses (capture.py). A writer thread wakes 30
times a second, takes the latest frame's content area, scales it to fit
1920 x 1080, converts it to YUV 4:2:0 and pipes it to ffmpeg, which
encodes H.264 (on the NVIDIA GPU if it can, else on the CPU). Frames are
repeated when needed so that video time is wall time from `started`, the
zero the run log's step times share. The MP4 is fragmented, so a video cut
short still plays. With no ffmpeg there's no video: not_recorded says why
and the session runs on. ffmpeg comes from the imageio-ffmpeg package.
Decisions 2026-11-24 (video); design docs/design/F3.1.md.

Built for S3.1.1.
"""

import contextlib
import functools
import logging
import subprocess
import threading
import time
from pathlib import Path

import cv2
import numpy

from game_smoke_tester.capture import NoFrame, WindowCapture

FPS = 30
MAX_SIZE = (1920, 1080)
KEYFRAME_EVERY_S = 2  # also how often the fragmented MP4 is flushed
STOP_WAIT_S = 15
ENCODER_OPTIONS = {
    "h264_nvenc": ["-preset", "p4", "-b:v", "8M"],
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
            due = int((time.monotonic() - self.started) * self.fps) + 1
            try:
                while self.frames_written < due:
                    self._process.stdin.write(self._last)
                    self.frames_written += 1
            except OSError as error:  # ffmpeg died
                log.warning("Video stopped: ffmpeg's input closed (%s)", error)
                break
            next_frame_at = self.started + self.frames_written / self.fps
            time.sleep(max(0.0, next_frame_at - time.monotonic()))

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
