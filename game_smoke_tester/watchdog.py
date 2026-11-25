"""The watchdog: notice when the game crashes or stops responding while its session runs.

The run command (run.py) wraps each game's session in a Watchdog, on the
LaunchedGame from the launcher (launcher.py) and the StopSignal the agent
loop (agent.py) checks every step. A thread holds a handle to the game's
own process and waits on it in short slices, so an exit is seen the moment
it happens, with its exit code. Any exit before the session ends is a
crash: a "crash" issue goes into the run log (run_log.py) at once, and the
stop signal is set so the agent ends the session ("stopped: crash").

Between waits it pings the game's window: a no-op message (WM_NULL) sent
with a short timeout. A window that doesn't answer for 5 s in a row is
hung, from the first ping it didn't answer. (Windows' own IsHungAppWindow
called South of Midnight hung while it rendered and answered every ping:
B6.) A hang gets HANG_LIMIT_S to recover: if it does, one "hang" issue with
its duration is written and play goes on; if not, the issue is written and
the session stops ("stopped: hang"). A hang still going when the session
ends is written with its duration so far.

The watchdog ends with the session, before the tester closes the game, so
the tester's own close is never a crash. Windows calls go through ctypes.
Decisions 2026-11-25 (crashes; hangs); design docs/design/F2.1.md.

Built for S2.1.1 (crashes) and S2.1.2 (hangs); the ping for B6.
"""

import ctypes
import logging
import threading
import time
from ctypes import wintypes

import psutil

from game_smoke_tester.agent import StopSignal
from game_smoke_tester.launcher import CLOCK_SLACK_S, LaunchedGame
from game_smoke_tester.run_log import RunLog

POLL_S = 0.5  # how often the window is pinged; an exit is seen at once
PING_TIMEOUT_S = 0.5  # guessed: a responsive game answers within a frame or two
HANG_THRESHOLD_S = 5  # unanswered this long is a hang: Windows' "Not Responding" time, S2.1.2
HANG_LIMIT_S = 30  # after a hang is seen, how long it gets to recover (decisions 2026-11-25)
WM_NULL = 0x0000
SMTO_NORMAL = 0x0000  # not SMTO_ABORTIFHUNG: that asks Windows' own hung check (B6)
SYNCHRONIZE = 0x00100000
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
WAIT_OBJECT_0 = 0

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel32.WaitForSingleObject.restype = wintypes.DWORD
kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

user32 = ctypes.WinDLL("user32")
user32.IsWindow.argtypes = [wintypes.HWND]
user32.SendMessageTimeoutW.argtypes = [
    wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
    wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t),
]  # fmt: skip
user32.SendMessageTimeoutW.restype = ctypes.c_size_t

log = logging.getLogger(__name__)


class Watchdog:
    """Watches one game's process and window from __enter__ until __exit__.

    started is the time.monotonic() value session time counts from (the
    video's start), so issue times line up with the run log and the video.
    """

    def __init__(self, game: LaunchedGame, run_log: RunLog, stop: StopSignal, started: float):
        self.game = game
        self.run_log = run_log
        self.stop = stop
        self.started = started
        self._ending = threading.Event()
        self._thread: threading.Thread | None = None
        self._handle = None
        self._process: psutil.Process | None = None  # the fallback when no handle can be opened
        self._unanswered_since: float | None = None  # when the first unanswered ping was sent
        self._hang_seen = False  # unanswered for HANG_THRESHOLD_S: a hang, not yet written
        self._window_gone_noted = False

    def __enter__(self) -> Watchdog:
        if not self._still_running():
            self._crash(exit_code=None)  # gone before watching started: its exit code is lost
            return self
        # Holding a handle keeps the exit code readable and the process ID from being reused.
        self._handle = kernel32.OpenProcess(
            SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, False, self.game.pid
        )
        if not self._handle:
            log.warning(
                "Can't open the game's process %d (error %d): watching it without a handle, "
                "so a crash's exit code won't be known",
                self.game.pid,
                ctypes.get_last_error(),
            )
            self._process = psutil.Process(self.game.pid)
        self._thread = threading.Thread(target=self._watch, name="watchdog", daemon=True)
        self._thread.start()
        log.info("Watching %s (process %d) for a crash or hang", self.game.name, self.game.pid)
        return self

    def __exit__(self, *exc) -> None:
        """Stop watching (the session is over), before the tester closes the game."""
        self._ending.set()
        if self._thread is not None:
            self._thread.join()
        if self._hang_seen:  # the session ended mid-hang: record it so far
            self._end_hang(time.monotonic(), recovered=False)
        if self._handle:
            kernel32.CloseHandle(self._handle)
            self._handle = None

    def _still_running(self) -> bool:
        """True if the game's process is still the one launched (its ID not reused)."""
        try:
            process = psutil.Process(self.game.pid)
            return process.create_time() >= self.game.started_at - CLOCK_SLACK_S
        except psutil.NoSuchProcess:
            return False

    def _watch(self) -> None:
        while not self._ending.is_set():
            sent = time.monotonic()
            answered = self._window_answers()
            # After an unanswered ping, ping again at once: the ping itself took its timeout.
            # The exit check comes after the ping, so a game whose window vanished because it
            # died is a crash, not a hang that recovered.
            if self._exited_within(POLL_S if answered else 0):
                if self._hang_seen:  # it died while hung
                    self._end_hang(time.monotonic(), recovered=False)
                self._crash(self._exit_code())
                return
            if self._check_hang(sent, answered, time.monotonic()):
                self.stop.set("hang")
                return

    def _check_hang(self, sent: float, answered: bool, now: float) -> bool:
        """Follow a ping sent at sent and answered or not by now; True if a hang ran out of time."""
        if answered:
            if self._hang_seen:
                self._end_hang(now, recovered=True)
            self._unanswered_since = None
            return False
        if self._unanswered_since is None:
            self._unanswered_since = sent
        unanswered_s = now - self._unanswered_since
        if not self._hang_seen and unanswered_s >= HANG_THRESHOLD_S:
            self._hang_seen = True
            log.warning(
                "%s is not responding (since %.1f s)",
                self.game.name,
                self._unanswered_since - self.started,
            )
        if self._hang_seen and unanswered_s >= HANG_THRESHOLD_S + HANG_LIMIT_S:
            self._end_hang(now, recovered=False)
            return True
        return False

    def _window_answers(self) -> bool:
        """Send the game's window WM_NULL and wait up to PING_TIMEOUT_S for it to be handled.

        True if it was. A handle that's no longer a window counts as answering
        (noted once): hangs can't be seen through it.
        """
        if not user32.IsWindow(self.game.hwnd):
            if not self._window_gone_noted:
                log.warning("%s's window is gone: hangs can't be seen from now on", self.game.name)
                self._window_gone_noted = True
            return True
        result = ctypes.c_size_t()
        timeout_ms = int(PING_TIMEOUT_S * 1000)
        sent = user32.SendMessageTimeoutW(
            self.game.hwnd, WM_NULL, 0, 0, SMTO_NORMAL, timeout_ms, ctypes.byref(result)
        )
        return bool(sent)

    def _end_hang(self, now: float, recovered: bool) -> None:
        """Write the hang that began at _unanswered_since and ended (or was given up on) at now."""
        at_s = self._unanswered_since - self.started
        duration_s = round(now - self._unanswered_since, 1)
        self.run_log.issue(at_s, "hang", {"duration_s": duration_s, "recovered": recovered})
        log.warning(
            "%s: hang at %.1f s for %.1f s (%s)",
            self.game.name,
            at_s,
            duration_s,
            "recovered" if recovered else "not recovered",
        )
        self._unanswered_since = None
        self._hang_seen = False

    def _exited_within(self, timeout_s: float) -> bool:
        """Wait up to timeout_s for the game to exit; True if it has."""
        if self._handle:
            waited = kernel32.WaitForSingleObject(self._handle, int(timeout_s * 1000))
            return waited == WAIT_OBJECT_0
        time.sleep(timeout_s)
        return not self._process.is_running()

    def _exit_code(self) -> int | None:
        if not self._handle:
            return None
        code = wintypes.DWORD()
        if not kernel32.GetExitCodeProcess(self._handle, ctypes.byref(code)):
            return None
        return code.value

    def _crash(self, exit_code: int | None) -> None:
        """Record the crash now and stop the session."""
        at_s = time.monotonic() - self.started
        self.run_log.issue(at_s, "crash", {"exit_code": exit_code})
        log.warning(
            "%s crashed: it exited by itself at %.1f s (exit code %s)",
            self.game.name,
            at_s,
            exit_code,
        )
        self.stop.set("crash")
