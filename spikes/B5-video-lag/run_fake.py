"""Throwaway spike for B5: the real run command, measured, with the fake or the real model.

Runs game_smoke_tester.run.main() on games.toml and prints the video
writer's lag and the average time per frame spent grabbing, converting and
writing to ffmpeg, every 5 s. By default it uses tests/run_helpers.py's
FakeDecider (no model calls, no cost; it never gets past the title
screen) with a dummy key. With --real it uses the real model (costs money:
run it with `uv run --env-file .env`) and writes to runs/.

Run from the repo root:
  PYTHONPATH=. uv run python spikes/B5-video-lag/run_fake.py
  PYTHONPATH=. uv run --env-file .env python spikes/B5-video-lag/run_fake.py --real
The app never imports this.
"""

import os
import sys
import threading
import time
from pathlib import Path

from game_smoke_tester import recorder as recorder_module
from game_smoke_tester.capture import WindowCapture
from game_smoke_tester.recorder import Recorder
from game_smoke_tester.run import main
from tests.run_helpers import FakeDecider

timings = {"grab": [0.0, 0], "convert": [0.0, 0], "write": [0.0, 0]}
lock = threading.Lock()
active: list[Recorder] = []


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
    def __init__(self, pipe):
        self.pipe = pipe
        self.write = timed("write", pipe.write)

    def close(self):
        self.pipe.close()


original_enter = Recorder.__enter__
original_exit = Recorder.__exit__


def enter(self):
    result = original_enter(self)
    if self._process is not None:
        self._process.stdin = TimedPipe(self._process.stdin)
        active.append(self)
    return result


def exit_(self, *exc):
    start = time.monotonic()
    original_exit(self, *exc)
    print(f"recorder stopped in {time.monotonic() - start:.1f} s", flush=True)
    active.clear()


def report() -> None:
    while True:
        time.sleep(5)
        if not active:
            continue
        recorder = active[0]
        now = time.monotonic() - recorder.started
        due = int(now * recorder.fps) + 1
        with lock:
            parts = {k: (1000 * t / n if n else 0, n) for k, (t, n) in timings.items()}
            for value in timings.values():
                value[0], value[1] = 0.0, 0
        print(
            f"{now:5.0f} s  behind {due - recorder.frames_written:5d} frames  "
            + "  ".join(f"{k} {ms:6.1f} ms x{n}" for k, (ms, n) in parts.items()),
            flush=True,
        )


if __name__ == "__main__":
    real = "--real" in sys.argv
    recorder_module.to_yuv420 = timed("convert", recorder_module.to_yuv420)
    WindowCapture.latest_content = timed("grab", WindowCapture.latest_content)
    Recorder.__enter__ = enter
    Recorder.__exit__ = exit_
    threading.Thread(target=report, daemon=True).start()
    if real:
        sys.exit(main(["games.toml"]))
    os.environ["GEMINI_API_KEY"] = "dummy-key-for-the-fake-model"
    sys.exit(main(["games.toml"], make_decider=FakeDecider, runs_dir=Path("runs/b5-fake")))
