"""Spike for S1.5.3 AC2: kill the run command outright mid-session; does the game close?

Starts spikes/B5-video-lag/run_fake.py (the run command on games.toml with
the tests' fake model: no model calls), waits until the agent is playing,
kills the tester's own python.exe outright (TerminateProcess, as Task
Manager's End task does), then reports whether the game's process is still
running 5 s later.

Run from the repo root: PYTHONPATH=. uv run python spikes/S1.5.3-kill-on-close/kill_run.py
The app never imports this.
"""

import os
import subprocess
import sys
import time

import psutil

GAME_EXE = "SouthOfMidnight.exe"


def main() -> int:
    env = {**os.environ, "PYTHONPATH": "."}
    run = subprocess.Popen(
        [sys.executable, "spikes/B5-video-lag/run_fake.py"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=env,
    )
    for line in run.stdout:
        print("run:", line.rstrip(), flush=True)
        if "Agent playing" in line:
            break
    time.sleep(10)
    # The venv's python.exe starts the real interpreter: kill that one, the tester itself.
    tester = psutil.Process(run.pid).children()[0]
    games = [p for p in psutil.process_iter(["name"]) if p.info["name"] == GAME_EXE]
    print(f"killing the tester ({tester.pid}); game processes: {[g.pid for g in games]}")
    tester.kill()
    run.wait(timeout=10)
    run.stdout.close()
    time.sleep(5)
    left = [p.pid for p in games if p.is_running()]
    print(f"5 s later, game processes still running: {left}")
    return 0 if not left else 1


if __name__ == "__main__":
    sys.exit(main())
