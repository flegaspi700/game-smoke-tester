"""Throwaway probe for B6 (found during B5): does South of Midnight's window really stop responding?

Launches the first game in games.toml (no model calls, no recording) and,
twice a second for PROBE_S seconds, prints any change in: IsHungAppWindow,
whether the window answers WM_NULL within 1 s (SendMessageTimeout), whether
it's the foreground window, and its title. Then closes the game.

Run from the repo root: PYTHONPATH=. uv run python spikes/B6-false-hang/hang_probe.py [probe_s]
The app never imports this.
"""

import ctypes
import sys
import time
from ctypes import wintypes
from pathlib import Path

from game_smoke_tester.config import load_config
from game_smoke_tester.launcher import close, launch, window_title

WM_NULL = 0x0000
SMTO_ABORTIFHUNG = 0x0002
user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.IsHungAppWindow.argtypes = [wintypes.HWND]
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SendMessageTimeoutW.argtypes = [
    wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
    wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t),
]  # fmt: skip


def answers(hwnd: int) -> bool:
    result = ctypes.c_size_t()
    return bool(user32.SendMessageTimeoutW(hwnd, WM_NULL, 0, 0, 0, 1000, ctypes.byref(result)))


def main() -> int:
    probe_s = float(sys.argv[1]) if len(sys.argv) > 1 else 60
    game = load_config(Path("games.toml")).games[0]
    launched = launch(game)
    print(f"window {launched.hwnd}, process {launched.pid}", flush=True)
    start, last = time.monotonic(), None
    try:
        while time.monotonic() - start < probe_s:
            state = (
                bool(user32.IsHungAppWindow(launched.hwnd)),
                answers(launched.hwnd),
                user32.GetForegroundWindow() == launched.hwnd,
                window_title(launched.hwnd),
            )
            if state != last:
                hung, ok, front, title = state
                print(
                    f"{time.monotonic() - start:6.1f} s  hung={hung}  answers_1s={ok}  "
                    f"foreground={front}  title={title!r}",
                    flush=True,
                )
                last = state
            time.sleep(0.5)
    finally:
        print(f"closed: forced={close(launched).forced}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
