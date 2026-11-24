"""F3.1 acceptance test: a playable video of the whole session that lines up with the run log.

The stand-in game turns red 5 s after its window opens. The test logs an
event the moment the capture first sees red, then checks the video's first
red frame is at the logged time, give or take 1 s. Built for F3.1.
"""

import json
import sys
import time
from pathlib import Path

import pytest

from game_smoke_tester.capture import NoFrame, WindowCapture
from game_smoke_tester.config import GameConfig
from game_smoke_tester.launcher import close, launch
from game_smoke_tester.run_log import RunLog
from tests.video_helpers import read_video

STAND_IN_GAME = Path(__file__).parent / "stand_in_game.py"


def looks_red(image) -> bool:
    red, green, blue = image.resize((8, 8)).convert("RGB").getpixel((4, 4))
    return red > 150 and green < 90 and blue < 90


@pytest.mark.xfail(reason="F3.1 in progress: passes once S3.1.1 is done", strict=True)
def test_video_covers_the_session_and_lines_up_with_the_run_log(tmp_path):
    """F3.1 Done when: after a run against the stand-in game, the run folder holds a
    playable video of the whole session and a run log whose times line up with it
    (an event logged at time t shows in the video at t, give or take 1 s)."""
    from game_smoke_tester.recorder import Recorder

    game = GameConfig(
        name="Stand-in game",
        app_id=None,
        command=[sys.executable, str(STAND_IN_GAME), "--flash-after", "5"],
        process=None,
    )
    launched = launch(game, timeout_s=30)
    try:
        with (
            WindowCapture(launched.hwnd) as capture,
            Recorder(capture, tmp_path / "video.mp4") as recorder,
            RunLog(tmp_path / "run_log.jsonl") as log,
        ):
            log.meta(game="Stand-in game", settings={}, versions={})
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                image = capture.grab()
                if not isinstance(image, NoFrame) and looks_red(image):
                    log.issue(at_s=time.monotonic() - recorder.started, kind="flash", detail={})
                    break
                time.sleep(0.05)
            time.sleep(2)
            session_s = time.monotonic() - recorder.started
    finally:
        close(launched, timeout_s=5)

    lines = [json.loads(line) for line in (tmp_path / "run_log.jsonl").read_text().splitlines()]
    [flash] = [line for line in lines if line["type"] == "issue"]
    video = read_video(tmp_path / "video.mp4")
    assert abs(video.duration_s - session_s) <= 1, (video.duration_s, session_s)
    assert video.first_red_s is not None
    assert abs(video.first_red_s - flash["at_s"]) <= 1, (video.first_red_s, flash["at_s"])
