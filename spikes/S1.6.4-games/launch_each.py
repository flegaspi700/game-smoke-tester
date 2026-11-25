"""S1.6.4 AC1 check: the launcher starts and closes each game in games.toml.

For each game: launch it, note how long its window took and its size,
save one captured frame (runs/s164/<slug>.png) to check the capture's crop,
close it, and report whether it was forced and whether any of its process
is left. No model calls.

Run from the repo root: PYTHONPATH=. uv run python spikes/S1.6.4-games/launch_each.py
The app never imports this.
"""

import ctypes
import sys
import time
from ctypes import wintypes
from pathlib import Path

from game_smoke_tester.capture import NoFrame, WindowCapture
from game_smoke_tester.config import load_config
from game_smoke_tester.launcher import close, launch, processes_named
from game_smoke_tester.run import slug

SHOW_S = 5  # let the game draw a little before the frame is taken


def main() -> int:
    out = Path("runs/s164")
    out.mkdir(parents=True, exist_ok=True)
    user32 = ctypes.WinDLL("user32")
    for game in load_config(Path("games.toml")).games:
        started = time.monotonic()
        try:
            launched = launch(game)
        except Exception as error:
            print(f"{game.name}: DIDN'T LAUNCH: {error}", flush=True)
            continue
        window_s = time.monotonic() - started
        rect = wintypes.RECT()
        user32.GetWindowRect(launched.hwnd, ctypes.byref(rect))
        size = f"{rect.right - rect.left}x{rect.bottom - rect.top} at ({rect.left},{rect.top})"
        time.sleep(SHOW_S)
        with WindowCapture(launched.hwnd) as capture:
            frame = capture.grab()
        if isinstance(frame, NoFrame):
            shot = f"no frame: {frame.reason}"
        else:
            path = out / f"{slug(game.name)}.png"
            frame.save(path)
            shot = f"frame {frame.size[0]}x{frame.size[1]} -> {path}"
        closed = close(launched)
        time.sleep(2)
        left = [p.pid for p in processes_named(game.process)] if game.process else []
        print(
            f"{game.name}: window after {window_s:.1f} s, {size}; {shot}; "
            f"closed (forced={closed.forced}); left running: {left or 'none'}",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
