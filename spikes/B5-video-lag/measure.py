"""Throwaway spike for B5: where does the video writer's time go when it falls behind?

Launches the first game in games.toml (no model calls), records its window
with the real WindowCapture and Recorder for RECORD_S seconds, and every
5 s prints how many frames the writer is behind and the average time it
spent per frame on getting the frame, converting it, and writing to ffmpeg.
Then it times the recorder's stop and reads the video's length.

Run from the repo root: PYTHONPATH=. uv run python spikes/B5-video-lag/measure.py [record_s]
The app never imports this.
"""

import sys
import threading
import time
from pathlib import Path

from game_smoke_tester import recorder as recorder_module
from game_smoke_tester.capture import WindowCapture
from game_smoke_tester.config import load_config
from game_smoke_tester.launcher import close, launch
from game_smoke_tester.recorder import Recorder
from tests.video_helpers import read_video

timings = {"grab": [0.0, 0], "convert": [0.0, 0], "write": [0.0, 0]}
lock = threading.Lock()


def timed(name, function):
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        try:
            return function(*args, **kwargs)
        finally:
            with lock:
                timings[name][0] += time.perf_counter() - start
                timings[name][1] += 1

    return wrapper


class TimedPipe:
    """Stands in for ffmpeg's stdin, timing each write."""

    def __init__(self, pipe):
        self.pipe = pipe
        self.write = timed("write", pipe.write)

    def close(self):
        self.pipe.close()


def main() -> int:
    record_s = float(sys.argv[1]) if len(sys.argv) > 1 else 90
    out = Path("runs/b5-measure")
    out.mkdir(parents=True, exist_ok=True)
    video = out / "video.mp4"
    game = load_config(Path("games.toml")).games[0]
    print(f"launching {game.name}", flush=True)
    launched = launch(game)
    recorder_module.to_yuv420 = timed("convert", recorder_module.to_yuv420)
    try:
        with WindowCapture(launched.hwnd) as capture:
            capture.latest_content = timed("grab", capture.latest_content)
            with Recorder(capture, video) as recorder:
                recorder._process.stdin = TimedPipe(recorder._process.stdin)
                print(f"recording at {recorder.size} with {recorder.encoder}", flush=True)
                end = time.monotonic() + record_s
                while time.monotonic() < end:
                    time.sleep(5)
                    now = time.monotonic() - recorder.started
                    due = int(now * recorder.fps) + 1
                    with lock:
                        report = {
                            k: (1000 * total / count if count else 0, count)
                            for k, (total, count) in timings.items()
                        }
                        for value in timings.values():
                            value[0], value[1] = 0.0, 0
                    print(
                        f"{now:5.0f} s  behind {due - recorder.frames_written:5d} frames  "
                        + "  ".join(f"{k} {ms:6.1f} ms x{n}" for k, (ms, n) in report.items()),
                        flush=True,
                    )
                session_s = time.monotonic() - recorder.started
                stop_started = time.monotonic()
            print(f"recorder stopped in {time.monotonic() - stop_started:.1f} s", flush=True)
    finally:
        close(launched)
    print(f"session {session_s:.1f} s, video {read_video(video).duration_s:.1f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
