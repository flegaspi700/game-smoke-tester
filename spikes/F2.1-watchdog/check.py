"""Throwaway spike for F2.1: check the design's two risks.

  hang      Does a pygame window that stops taking messages count as hung
            (IsHungAppWindow)? Prints each change with its time.
  handle    Can a Game Pass game's process be opened with SYNCHRONIZE |
            PROCESS_QUERY_LIMITED_INFORMATION? Launches the first game in
            games.toml (no model calls), opens its process, closes the game.

Run from the repo root: uv run python spikes/F2.1-watchdog/check.py hang|handle
The app never imports this.
"""

import ctypes
import sys
import time
from ctypes import wintypes
from pathlib import Path

from game_smoke_tester.config import GameConfig, load_config
from game_smoke_tester.launcher import close, launch

SYNCHRONIZE = 0x00100000
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
WAIT_TIMEOUT = 0x102

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32.IsHungAppWindow.argtypes = [wintypes.HWND]
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


def check_hang() -> None:
    script = Path(__file__).with_name("hang_window.py")
    game = GameConfig(name="hang", app_id=None, command=[sys.executable, str(script)], process=None)
    launched = launch(game, timeout_s=30)  # the window must settle for 3 s first
    print("window found; it stops taking messages 3 s after opening, for 10 s")
    handle = kernel32.OpenProcess(
        SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, False, launched.pid
    )
    start = time.monotonic()
    last = None
    while kernel32.WaitForSingleObject(handle, 250) == WAIT_TIMEOUT:
        hung = bool(user32.IsHungAppWindow(launched.hwnd))
        if hung != last:
            is_window = bool(user32.IsWindow(launched.hwnd))
            print(f"{time.monotonic() - start:6.2f} s  hung={hung}  is_window={is_window}")
            last = hung
    code = wintypes.DWORD()
    kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
    print(f"{time.monotonic() - start:6.2f} s  exited, code {code.value}")
    kernel32.CloseHandle(handle)


def check_handle() -> None:
    game = load_config(Path("games.toml")).games[0]
    print(f"launching {game.name}")
    launched = launch(game)
    try:
        handle = kernel32.OpenProcess(
            SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, False, launched.pid
        )
        error = ctypes.get_last_error()
        print(f"pid {launched.pid}: handle {'opened' if handle else f'FAILED (error {error})'}")
        if handle:
            waited = kernel32.WaitForSingleObject(handle, 0)
            code = wintypes.DWORD()
            ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
            state = "timeout (running)" if waited == WAIT_TIMEOUT else waited
            print(f"wait: {state}; exit code read ok={bool(ok)} value={code.value}")
            print("(259 = still active)")
            print(f"hung now: {bool(user32.IsHungAppWindow(launched.hwnd))}")
            kernel32.CloseHandle(handle)
    finally:
        result = close(launched)
        print(f"closed: forced={result.forced}")


if __name__ == "__main__":
    {"hang": check_hang, "handle": check_handle}[sys.argv[1]]()
