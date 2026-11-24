"""Test helper: read a recorded video back, frame by frame, with OpenCV.

The recording tests (test_recorder.py, test_f3_1_acceptance.py) use it to
check a video plays from start to end, how long it is, and when a red
frame (the stand-in game's --flash-after) first shows. Built for F3.1.
"""

from dataclasses import dataclass
from pathlib import Path

import cv2


@dataclass(frozen=True)
class VideoInfo:
    frames: int
    fps: float
    width: int
    height: int
    first_red_s: float | None  # time of the first mostly-red frame, if any

    @property
    def duration_s(self) -> float:
        return self.frames / self.fps if self.fps else 0.0


def read_video(path: Path) -> VideoInfo:
    """Decode every frame of path. Fails the test if it can't be opened."""
    video = cv2.VideoCapture(str(path))
    assert video.isOpened(), f"can't open {path}"
    fps = video.get(cv2.CAP_PROP_FPS)
    width = int(video.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(video.get(cv2.CAP_PROP_FRAME_HEIGHT))
    frames, first_red = 0, None
    while True:
        ok, frame = video.read()
        if not ok:
            break
        if first_red is None and is_red(frame):
            first_red = frames / fps
        frames += 1
    video.release()
    return VideoInfo(frames, fps, width, height, first_red)


def is_red(bgr) -> bool:
    """True if a BGR frame is mostly the stand-in game's flash red."""
    blue, green, red = (float(bgr[:, :, channel].mean()) for channel in range(3))
    return red > 150 and green < 90 and blue < 90
