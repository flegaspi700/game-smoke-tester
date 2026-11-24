"""Integration tests for game_smoke_tester.recorder against the stand-in game (S3.1.1).

Each test records the real stand-in window through the real capture and
the bundled ffmpeg, then reads the video back with OpenCV
(tests/video_helpers.py). The 30 s test takes about 40 s.
"""

import sys
import time
from pathlib import Path

import pytest

from game_smoke_tester import recorder as recorder_module
from game_smoke_tester.capture import NoFrame, WindowCapture
from game_smoke_tester.config import GameConfig
from game_smoke_tester.launcher import close, launch
from game_smoke_tester.recorder import Recorder
from tests.video_helpers import read_video

STAND_IN_GAME = Path(__file__).parent / "stand_in_game.py"


@pytest.fixture
def game():
    config = GameConfig(
        name="Stand-in game",
        app_id=None,
        command=[sys.executable, str(STAND_IN_GAME)],
        process=None,
    )
    launched = launch(config, timeout_s=30)
    yield launched
    close(launched, timeout_s=5)


# --- S3.1.1 AC1: 30 s recorded gives a 30 s MP4, at most 1080p, that plays ---


def test_thirty_seconds_recorded_gives_a_thirty_second_video_that_plays(game, tmp_path):
    """S3.1.1 AC1"""
    path = tmp_path / "video.mp4"
    with WindowCapture(game.hwnd) as capture, Recorder(capture, path) as recorder:
        time.sleep(30)

    assert recorder.not_recorded is None
    assert recorder.encoder in {"h264_nvenc", "libx264"}
    video = read_video(path)
    assert abs(video.duration_s - 30) <= 1, video.duration_s
    assert video.fps == pytest.approx(30, abs=0.5)
    assert video.width <= 1920 and video.height <= 1080
    assert video.width % 2 == 0 and video.height % 2 == 0
    assert abs(video.width / video.height - 4 / 3) < 0.02  # the stand-in's 800 x 600 content


# --- S3.1.1 AC2: the window closing mid-recording keeps the video so far ---


def test_window_closing_mid_recording_keeps_a_video_that_plays(game, tmp_path):
    """S3.1.1 AC2 (closed after about 5 s; the recorder runs on for 3 s more)"""
    path = tmp_path / "video.mp4"
    with WindowCapture(game.hwnd) as capture, Recorder(capture, path) as recorder:
        time.sleep(5)
        closed_at = time.monotonic() - recorder.started
        close(game, timeout_s=5)
        time.sleep(3)

    video = read_video(path)
    assert video.frames > 0
    assert abs(video.duration_s - closed_at) <= 1, (video.duration_s, closed_at)


# --- S3.1.1 AC3: no encoder means no video, and the session runs on ---


@pytest.mark.parametrize(
    "ffmpeg",
    [FileNotFoundError("ffmpeg not found"), "C:/no/such/ffmpeg.exe"],
    ids=["ffmpeg missing", "ffmpeg won't start"],
)
def test_missing_encoder_records_nothing_and_the_session_runs_on(
    game, tmp_path, monkeypatch, ffmpeg
):
    """S3.1.1 AC3"""

    def find_ffmpeg():
        if isinstance(ffmpeg, Exception):
            raise ffmpeg
        return ffmpeg

    monkeypatch.setattr(recorder_module, "find_ffmpeg", find_ffmpeg)
    path = tmp_path / "video.mp4"

    with WindowCapture(game.hwnd) as capture, Recorder(capture, path) as recorder:
        image = capture.grab()

    assert recorder.not_recorded and "ffmpeg" in recorder.not_recorded
    assert recorder.encoder is None
    assert not isinstance(image, NoFrame)
    assert not path.exists()
