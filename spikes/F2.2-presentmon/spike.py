"""Throwaway spike for F2.2: check the design's three PresentMon risks.

1. PresentMon traces without admin rights (owner in Performance Log Users).
2. Ctrl+Break stops it cleanly and its CSV is complete.
3. It sees the pygame stand-in game's frames, on time.monotonic()'s clock.

Run from the repo root: uv run python spikes/F2.2-presentmon/spike.py <out folder>
The app never imports this.
"""

import csv
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

STAND_IN = Path("tests/stand_in_game.py")
RECORD_S = 10


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / "frame_times.csv"
    print("monotonic clock:", time.get_clock_info("monotonic"))
    print("presentmon:", shutil.which("presentmon"))

    game_cmd = sys.argv[2:] or [str(STAND_IN), "--tag", "spike-f2.2"]
    game = subprocess.Popen([sys.executable, *game_cmd])
    time.sleep(3)  # let the window open
    import psutil

    tree = [psutil.Process(game.pid), *psutil.Process(game.pid).children(recursive=True)]
    print("process tree:", [(q.pid, q.name()) for q in tree])
    target_pid = tree[-1].pid  # the venv launcher starts the real python as a child
    started = time.monotonic()
    pm = subprocess.Popen(
        [
            "presentmon",
            "--process_id",
            str(target_pid),
            "--output_file",
            str(csv_path),
            "--session_name",
            "game_smoke_tester",
            "--stop_existing_session",
            "--qpc_time_ms",
            "--no_console_stats",
        ],
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    time.sleep(RECORD_S)
    print("presentmon still running after record:", pm.poll() is None)
    stop_at = time.monotonic()
    pm.send_signal(signal.CTRL_BREAK_EVENT)
    try:
        output, _ = pm.communicate(timeout=5)
        print(f"presentmon exited {pm.returncode} after {time.monotonic() - stop_at:.2f} s")
    except subprocess.TimeoutExpired:
        pm.kill()
        output, _ = pm.communicate()
        print("presentmon did NOT exit on Ctrl+Break; killed")
    print("presentmon output:", output.decode("utf-8", "replace")[:2000])
    game.kill()
    game.wait()

    if not csv_path.exists():
        print("NO CSV")
        return 1
    with csv_path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    print("columns:", list(rows[0].keys()) if rows else "none")
    print("rows:", len(rows))
    if not rows:
        return 1
    time_col = next(c for c in rows[0] if c.lower().startswith("cpustart") or c == "TimeInSeconds")
    print("time column:", time_col, "first:", rows[0][time_col], "last:", rows[-1][time_col])
    print("session started (monotonic ms):", started * 1000, "stopped:", stop_at * 1000)
    frames_ms = [float(r["MsBetweenPresents"]) for r in rows[1:]]
    mean = sum(frames_ms) / len(frames_ms)
    print(f"average FPS: {1000 / mean:.2f} over {len(frames_ms)} frames")
    print("PresentMode:", {r.get("PresentMode") for r in rows})
    return 0


if __name__ == "__main__":
    sys.exit(main())
