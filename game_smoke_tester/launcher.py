"""Start a game, find its own main window, and (S1.2.3) close it again.

The run command (F1.5) calls launch() for each GameConfig from config.py and
hands the LaunchedGame's process and window to screen capture, the watchdogs
and the agent loop. Design: docs/design/F1.2.md.

Which processes are the game's:
- A command is started paused, put in a Windows job object, then resumed.
  Every process it starts joins the job, even through launchers that exit
  straight away, so the job lists exactly the launch's processes
  (decisions 2026-11-24, tracking a command launch with a job object).
- An app ID (PC Game Pass) is started through explorer.exe, which gives no
  process ID, and the process it starts is a launch helper, not the game.
  So the game is any process with the configured exe name created at or
  after launch (decisions 2026-11-24, launching Game Pass games). Each one
  is added to the launch's job as soon as it's found.

Every launch's job has "kill on job close", and its handle is kept open in
LaunchedGame.job until close(). If the tester is killed outright, Windows
closes the handle and so ends the game (S1.5.3; decisions 2026-11-25,
closing the game when the tester is killed).

Once found, the game's window is brought to the front (bring_to_front), so it takes
the controller's input even when the run was started from the panel in a browser.
Windows only lets a program take the foreground in some cases; LaunchedGame.in_front
says whether it worked.

Windows calls go through ctypes (user32, kernel32), processes through psutil.
Built for S1.2.2 and S1.2.3; the kill-on-close job for S1.5.3; leftovers() for S1.6.2;
bring_to_front() for S5.2.2.
"""

import ctypes
import logging
import subprocess
import sys
import time
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

import psutil

from game_smoke_tester.config import GameConfig, load_config

MIN_WINDOW_WIDTH = 640
MIN_WINDOW_HEIGHT = 360
WINDOW_SETTLE_S = 3  # the same window must stay the pick this long (skips splash screens)
POLL_S = 0.5
CLOCK_SLACK_S = 0.5  # process start times and time.time() can disagree by a few ms
END_WAIT_S = 5
NEVER_END = {"explorer.exe"}  # launching by app ID goes through it; it's the Windows shell

CREATE_SUSPENDED = 0x00000004
WM_CLOSE = 0x0010
PROCESS_SET_QUOTA = 0x0100
PROCESS_TERMINATE = 0x0001
JOB_OBJECT_BASIC_PROCESS_ID_LIST = 3
JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
MAX_JOB_PROCESSES = 256

user32 = ctypes.WinDLL("user32")
EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [EnumWindowsProc, wintypes.LPARAM]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsIconic.argtypes = [wintypes.HWND]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.IsWindow.argtypes = [wintypes.HWND]
user32.GetForegroundWindow.restype = wintypes.HWND
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.BringWindowToTop.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
SW_RESTORE, SW_SHOW = 9, 5

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
kernel32.CreateJobObjectW.restype = wintypes.HANDLE
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
kernel32.QueryInformationJobObject.argtypes = [
    wintypes.HANDLE,
    ctypes.c_int,
    wintypes.LPVOID,
    wintypes.DWORD,
    wintypes.LPVOID,
]
kernel32.SetInformationJobObject.argtypes = [
    wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD,
]  # fmt: skip
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

log = logging.getLogger(__name__)

# Started games outlive launch(). Python warns when a Popen object is dropped while its
# process still runs, so keep them for the life of the program.
started_processes: list[subprocess.Popen] = []


class JobProcessIdList(ctypes.Structure):
    """JOBOBJECT_BASIC_PROCESS_ID_LIST, with room for MAX_JOB_PROCESSES IDs."""

    _fields_ = [
        ("assigned", wintypes.DWORD),
        ("listed", wintypes.DWORD),
        ("pids", ctypes.c_size_t * MAX_JOB_PROCESSES),
    ]


class BasicLimits(ctypes.Structure):
    """JOBOBJECT_BASIC_LIMIT_INFORMATION."""

    _fields_ = [
        ("per_process_user_time", ctypes.c_longlong),
        ("per_job_user_time", ctypes.c_longlong),
        ("limit_flags", wintypes.DWORD),
        ("minimum_working_set", ctypes.c_size_t),
        ("maximum_working_set", ctypes.c_size_t),
        ("active_process_limit", wintypes.DWORD),
        ("affinity", ctypes.c_size_t),
        ("priority_class", wintypes.DWORD),
        ("scheduling_class", wintypes.DWORD),
    ]


class ExtendedLimits(ctypes.Structure):
    """JOBOBJECT_EXTENDED_LIMIT_INFORMATION; only basic.limit_flags is used."""

    _fields_ = [
        ("basic", BasicLimits),
        ("io_counters", ctypes.c_ulonglong * 6),
        ("process_memory_limit", ctypes.c_size_t),
        ("job_memory_limit", ctypes.c_size_t),
        ("peak_process_memory_used", ctypes.c_size_t),
        ("peak_job_memory_used", ctypes.c_size_t),
    ]


class Job:
    """A Windows job object whose processes end when it's closed, or when the tester dies.

    Windows closes a dead process's handles, and "kill on job close" then
    ends every process in the job (S1.5.3).
    """

    def __init__(self):
        self.handle = kernel32.CreateJobObjectW(None, None)
        limits = ExtendedLimits()
        limits.basic.limit_flags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        ok = self.handle and kernel32.SetInformationJobObject(
            self.handle,
            JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
            ctypes.byref(limits),
            ctypes.sizeof(limits),
        )
        if not ok:
            error = ctypes.get_last_error()
            self.close()
            raise OSError(f"couldn't create a kill-on-close job object (error {error})")

    def add(self, pid: int) -> bool:
        """Put process pid in the job; False (with the reason logged) if Windows refuses."""
        handle = kernel32.OpenProcess(PROCESS_SET_QUOTA | PROCESS_TERMINATE, False, pid)
        added = bool(handle) and bool(kernel32.AssignProcessToJobObject(self.handle, handle))
        error = ctypes.get_last_error()
        if handle:
            kernel32.CloseHandle(handle)
        if not added:
            log.warning("Couldn't add process %d to the launch's job (error %d)", pid, error)
        return added

    def pids(self) -> set[int]:
        """IDs of the processes still running in the job."""
        if not self.handle:
            return set()
        info = JobProcessIdList()
        ok = kernel32.QueryInformationJobObject(
            self.handle,
            JOB_OBJECT_BASIC_PROCESS_ID_LIST,
            ctypes.byref(info),
            ctypes.sizeof(info),
            None,
        )
        return set(info.pids[: info.listed]) if ok else set()

    def close(self) -> None:
        """Close the job, which ends any process still in it. Safe to call twice."""
        if self.handle:
            kernel32.CloseHandle(self.handle)
            self.handle = None


class LaunchError(Exception):
    """The game couldn't be started, or showed no window in time. The message says why."""


@dataclass(frozen=True)
class LaunchedGame:
    """A running game: its own process (not a launcher's) and its main window."""

    name: str
    pid: int
    hwnd: int
    started_at: float  # time.time() just before launch
    job: Job | None = None  # kept open for the session: the game ends if the tester dies
    in_front: bool = True  # whether its window ended up in front once found (S5.2.2)


@dataclass(frozen=True)
class CloseResult:
    """How a game was closed."""

    forced: bool  # True if the process tree had to be ended
    already_exited: bool


def close(game: LaunchedGame, timeout_s: float = 15) -> CloseResult:
    """Ask game's window to close, then end its process tree if it's still running after timeout_s.

    Posting WM_CLOSE is the same as clicking the window's X. A game that has
    already exited (or whose process ID now belongs to a newer process) is
    reported as already_exited, not an error. The launch's job is closed
    last, which ends anything of the game's still in it.
    """
    try:
        return close_game(game, timeout_s)
    finally:
        if game.job is not None:
            game.job.close()


def close_game(game: LaunchedGame, timeout_s: float) -> CloseResult:
    try:
        process = psutil.Process(game.pid)
        if process.create_time() < game.started_at - CLOCK_SLACK_S:
            return CloseResult(forced=False, already_exited=True)  # the ID was reused
        family = [process, *process.children(recursive=True)]
    except psutil.NoSuchProcess:
        return CloseResult(forced=False, already_exited=True)

    user32.PostMessageW(game.hwnd, WM_CLOSE, 0, 0)
    _, still_running = psutil.wait_procs([process], timeout=timeout_s)
    end_processes([member for member in family if member.is_running()])
    return CloseResult(forced=bool(still_running), already_exited=False)


def launch(game: GameConfig, timeout_s: float = 120) -> LaunchedGame:
    """Start game and wait for its main window, for up to timeout_s seconds.

    Raises LaunchError if the game is already running, its launch target
    doesn't exist, or no window settles in time. If no window settles, or
    the wait is interrupted (Ctrl+C, an error), every process the launch
    started is ended first.
    """
    if game.process and processes_named(game.process):
        raise LaunchError(f"{game.name}: {game.process} is already running; close it first")

    started_at = time.time()
    job = start(game)
    try:
        found = wait_for_main_window(game, job, started_at, time.monotonic() + timeout_s)
    except BaseException:  # Ctrl+C or any error mid-launch: end what was started
        end_processes(game_processes(game, job, started_at))
        job.close()
        raise
    if found is None:
        processes = game_processes(game, job, started_at)
        state = launch_state(processes)
        end_processes(processes)
        job.close()
        raise LaunchError(
            f"{game.name}: no window from the game within {timeout_s:g} s{waited_for(game)}."
            f" At the timeout: {state}"
        )
    pid, hwnd = found
    in_front = bring_to_front(hwnd)
    return LaunchedGame(
        name=game.name, pid=pid, hwnd=hwnd, started_at=started_at, job=job, in_front=in_front
    )


def bring_to_front(hwnd: int) -> bool:
    """Put the window in front, so it gets the keyboard and the controller's input;
    returns whether it really is in front afterwards.

    Windows lets a program take the foreground only in some cases (it must
    have had the last input, roughly), and the owner's last click was in the
    browser. The usual way around it: attach this thread to the foreground
    window's input thread, so Windows treats the request as coming from it,
    then restore, raise and focus the window. A gone window (0) is never in
    front.
    """
    if not hwnd or not user32.IsWindow(hwnd):
        return False
    foreground = user32.GetForegroundWindow()
    if foreground == hwnd:
        return True
    this_thread = kernel32.GetCurrentThreadId()
    their_thread = user32.GetWindowThreadProcessId(foreground, None) if foreground else 0
    attached = bool(
        their_thread
        and their_thread != this_thread
        and user32.AttachThreadInput(this_thread, their_thread, True)
    )
    try:
        user32.ShowWindow(hwnd, SW_RESTORE if user32.IsIconic(hwnd) else SW_SHOW)
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(this_thread, their_thread, False)
    return user32.GetForegroundWindow() == hwnd


def start(game: GameConfig) -> Job:
    """Start game's launch target; returns the launch's kill-on-close job.

    A command is in the job before it runs. An app ID's game is added to it
    later, as wait_for_main_window() finds it.
    """
    job = Job()
    if game.app_id:
        # explorer.exe hands the launch to the shell and exits straight away.
        subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{game.app_id}"]).wait(END_WAIT_S)
        return job

    try:
        process = subprocess.Popen(game.command, creationflags=CREATE_SUSPENDED)
    except OSError as error:
        job.close()
        raise LaunchError(
            f"{game.name}: launch target not found: {game.command[0]} ({error.strerror})"
        ) from None
    started_processes.append(process)
    if not job.add(process.pid):
        process.kill()
        job.close()
        raise LaunchError(f"{game.name}: couldn't track the launched process")
    psutil.Process(process.pid).resume()
    return job


def waited_for(game: GameConfig) -> str:
    if game.app_id:
        return f" (app_id {game.app_id}, process {game.process}: check both)"
    if game.process:
        return f" (waited for process {game.process})"
    return ""


def launch_state(processes: list[psutil.Process]) -> str:
    """What a launch's processes were doing, for a timeout's message (B4).

    Names the processes still running and every visible window they own, so
    a timeout shows whether the game had exited, had no window, or had a
    window that never stayed the pick for WINDOW_SETTLE_S.
    """
    running = []
    for process in processes:
        try:
            running.append(f"{process.name()} {process.pid}")
        except psutil.NoSuchProcess:
            continue
    if not running:
        return "no process from the launch was running"
    pids = {process.pid for process in processes}
    seen = [
        f"'{window_title(hwnd)}' {width}x{height}{' (minimised)' if user32.IsIconic(hwnd) else ''}"
        for _, hwnd, width, height in visible_windows(pids)
    ]
    count = f"{len(running)} process{'es' if len(running) > 1 else ''}"
    windows = f"windows: {', '.join(seen)}" if seen else "no visible windows"
    return f"{count} running ({', '.join(running)}); {windows}"


def wait_for_main_window(
    game: GameConfig, job: Job, started_at: float, deadline: float
) -> tuple[int, int] | None:
    """Poll until one window has been the game's main window for WINDOW_SETTLE_S.

    Every game process found that isn't in job yet (an app ID's game) is
    added to it at once. Returns (pid, hwnd), or None if the deadline
    passes first.
    """
    pick: tuple[int, int] | None = None
    picked_at = 0.0
    added: set[int] = set()
    while time.monotonic() < deadline:
        processes = game_processes(game, job, started_at)
        in_job = job.pids()
        for process in processes:
            if process.pid not in in_job and process.pid not in added:
                job.add(process.pid)
                added.add(process.pid)  # tried once: a refusal is logged, not retried
        pids = {process.pid for process in processes}
        current = largest_window(pids)
        if current != pick:
            pick, picked_at = current, time.monotonic()
        elif pick is not None and time.monotonic() - picked_at >= WINDOW_SETTLE_S:
            return pick
        time.sleep(POLL_S)
    return None


def game_processes(game: GameConfig, job: Job, started_at: float) -> list[psutil.Process]:
    """The launch's processes: those in its job, plus any named game.process started since.

    explorer.exe is never included.
    """
    in_job = job.pids()
    wanted = (game.process or "").lower()
    found = []
    for process in psutil.process_iter(["name", "create_time"]):
        name = (process.info["name"] or "").lower()
        if name in NEVER_END:
            continue
        started_since = (process.info["create_time"] or 0) >= started_at - CLOCK_SLACK_S
        if process.pid in in_job or (wanted and name == wanted and started_since):
            found.append(process)
    return found


def largest_window(pids: set[int]) -> tuple[int, int] | None:
    """The largest visible top-level window owned by pids, at least the minimum size.

    Returns (pid, hwnd), or None if there's no such window.
    """
    best: tuple[int, int] | None = None
    best_area = 0
    for pid, hwnd, width, height in visible_windows(pids):
        big_enough = width >= MIN_WINDOW_WIDTH and height >= MIN_WINDOW_HEIGHT
        if big_enough and width * height > best_area:
            best, best_area = (pid, hwnd), width * height
    return best


def visible_windows(pids: set[int]) -> list[tuple[int, int, int, int]]:
    """Visible top-level windows owned by pids, as (pid, hwnd, width, height)."""
    found = []

    def visit(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value in pids and user32.IsWindowVisible(hwnd):
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            found.append((owner.value, hwnd, rect.right - rect.left, rect.bottom - rect.top))
        return True

    user32.EnumWindows(EnumWindowsProc(visit), 0)
    return found


def processes_named(name: str) -> list[psutil.Process]:
    wanted = name.lower()
    return [p for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower() == wanted]


def leftovers(launched: LaunchedGame, game: GameConfig) -> list[psutil.Process]:
    """What a game that should be closed by now left running (S1.6.2).

    Anything still in its launch's job, its own process if still alive (not
    a newer process with the same ID), and any process with its exe name
    started since it launched. explorer.exe is never included.
    """
    found: dict[int, psutil.Process] = {}
    candidates = list(launched.job.pids()) if launched.job is not None else []
    candidates.append(launched.pid)
    for pid in candidates:
        try:
            found[pid] = psutil.Process(pid)
        except psutil.NoSuchProcess:
            continue
    if game.process:
        for process in processes_named(game.process):
            found[process.pid] = process
    since = launched.started_at - CLOCK_SLACK_S
    alive = []
    for process in found.values():
        try:
            if process.create_time() >= since and process.name().lower() not in NEVER_END:
                alive.append(process)
        except psutil.NoSuchProcess:
            continue
    return alive


def end_processes(processes: list[psutil.Process]) -> None:
    """End each process and its descendants, and wait for them to go."""
    doomed: dict[int, psutil.Process] = {}
    for process in processes:
        try:
            for member in [process, *process.children(recursive=True)]:
                doomed[member.pid] = member
        except psutil.NoSuchProcess:
            continue
    for process in doomed.values():
        try:
            if process.name().lower() not in NEVER_END:
                process.kill()
        except psutil.NoSuchProcess:
            pass
    psutil.wait_procs(list(doomed.values()), timeout=END_WAIT_S)


def window_title(hwnd: int) -> str:
    buffer = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buffer, len(buffer))
    return buffer.value


def main() -> int:
    """Manual check (S1.2.2 AC2): launch the first game in a config, describe it, close it.

    Usage: uv run python -m game_smoke_tester.launcher games.toml
    """
    if len(sys.argv) != 2:
        print(main.__doc__)
        return 2
    game = load_config(Path(sys.argv[1])).games[0]
    print(f"Launching {game.name} ...")
    launched = launch(game)
    rect = wintypes.RECT()
    user32.GetWindowRect(launched.hwnd, ctypes.byref(rect))
    size = f"{rect.right - rect.left} x {rect.bottom - rect.top}"
    print(f"Process: {psutil.Process(launched.pid).name()} (PID {launched.pid})")
    print(f"Window:  '{window_title(launched.hwnd)}', {size}, handle {launched.hwnd}")
    input("Check the game's window, then press Enter to close the game ... ")
    result = close(launched)
    print(f"Closed:  forced={result.forced}, already exited={result.already_exited}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
