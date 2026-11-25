"""Throwaway spike for B5: the real run command, with the tests' fake model, measured.

Runs game_smoke_tester.run.main() on games.toml with tests/run_helpers.py's
FakeDecider (no model calls, no cost; it reports gameplay and waits 0.5 s
per step), and prints the video writer's lag and timings every 5 s, as
measure.py does. Set GEMINI_API_KEY to a dummy so the key check passes.

Run from the repo root: PYTHONPATH=. uv run python spikes/B5-video-lag/run_fake.py
The app never imports this.
"""

import os
import sys
import threading
import time
from pathlib import Path

from game_smoke_tester import recorder as recorder_module
from game_smoke_tester.recorder import Recorder
from game_smoke_tester.run import main
from tests.run_helpers import FakeDecider

timings = {"convert": [0.0, 0], "write": [0.0, 0]}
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
    os.environ["GEMINI_API_KEY"] = "dummy-key-for-the-fake-model"
    recorder_module.to_yuv420 = timed("convert", recorder_module.to_yuv420)
    Recorder.__enter__ = enter
    Recorder.__exit__ = exit_
    threading.Thread(target=report, daemon=True).start()
    sys.exit(main(["games.toml"], make_decider=FakeDecider, runs_dir=Path("runs/b5-fake")))
