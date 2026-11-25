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
  after launch (decisions 2026-11-24, launching Game Pass games).

Windows calls go through ctypes (user32, kernel32), processes through psutil.
Built for S1.2.2 and S1.2.3.
"""

import ctypes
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
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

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


class LaunchError(Exception):
    """The game couldn't be started, or showed no window in time. The message says why."""


@dataclass(frozen=True)
class LaunchedGame:
    """A running game: its own process (not a launcher's) and its main window."""

    name: str
    pid: int
    hwnd: int
    started_at: float  # time.time() just before launch


@dataclass(frozen=True)
class CloseResult:
    """How a game was closed."""

    forced: bool  # True if the process tree had to be ended
    already_exited: bool


def close(game: LaunchedGame, timeout_s: float = 15) -> CloseResult:
    """Ask game's window to close, then end its process tree if it's still running after timeout_s.

    Posting WM_CLOSE is the same as clicking the window's X. A game that has
    already exited (or whose process ID now belongs to a newer process) is
    reported as already_exited, not an error.
    """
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
        try:
            found = wait_for_main_window(game, job, started_at, time.monotonic() + timeout_s)
        except BaseException:  # Ctrl+C or any error mid-launch: end what was started
            end_processes(game_processes(game, job, started_at))
            raise
        if found is None:
            processes = game_processes(game, job, started_at)
            state = launch_state(processes)
            end_processes(processes)
            raise LaunchError(
                f"{game.name}: no window from the game within {timeout_s:g} s{waited_for(game)}."
                f" At the timeout: {state}"
            )
    finally:
        if job:
            kernel32.CloseHandle(job)
    pid, hwnd = found
    return LaunchedGame(name=game.name, pid=pid, hwnd=hwnd, started_at=started_at)


def start(game: GameConfig) -> int | None:
    """Start game's launch target. Returns the job handle for a command, None for an app ID."""
    if game.app_id:
        # explorer.exe hands the launch to the shell and exits straight away.
        subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{game.app_id}"]).wait(END_WAIT_S)
        return None

    try:
        process = subprocess.Popen(game.command, creationflags=CREATE_SUSPENDED)
    except OSError as error:
        raise LaunchError(
            f"{game.name}: launch target not found: {game.command[0]} ({error.strerror})"
        ) from None
    started_processes.append(process)
    job = kernel32.CreateJobObjectW(None, None)
    handle = kernel32.OpenProcess(PROCESS_SET_QUOTA | PROCESS_TERMINATE, False, process.pid)
    assigned = bool(job and handle and kernel32.AssignProcessToJobObject(job, handle))
    error_code = ctypes.get_last_error()
    if handle:
        kernel32.CloseHandle(handle)
    if not assigned:
        process.kill()
        if job:
            kernel32.CloseHandle(job)
        raise LaunchError(f"{game.name}: couldn't track the launched process (error {error_code})")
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
    game: GameConfig, job: int | None, started_at: float, deadline: float
) -> tuple[int, int] | None:
    """Poll until one window has been the game's main window for WINDOW_SETTLE_S.

    Returns (pid, hwnd), or None if the deadline passes first.
    """
    pick: tuple[int, int] | None = None
    picked_at = 0.0
    while time.monotonic() < deadline:
        pids = {process.pid for process in game_processes(game, job, started_at)}
        current = largest_window(pids)
        if current != pick:
            pick, picked_at = current, time.monotonic()
        elif pick is not None and time.monotonic() - picked_at >= WINDOW_SETTLE_S:
            return pick
        time.sleep(POLL_S)
    return None


def game_processes(game: GameConfig, job: int | None, started_at: float) -> list[psutil.Process]:
    """The launch's processes: those in its job, plus any named game.process started since.

    explorer.exe is never included.
    """
    in_job = job_pids(job) if job else set()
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


def job_pids(job: int) -> set[int]:
    """IDs of the processes still running in job."""
    info = JobProcessIdList()
    ok = kernel32.QueryInformationJobObject(
        job, JOB_OBJECT_BASIC_PROCESS_ID_LIST, ctypes.byref(info), ctypes.sizeof(info), None
    )
    return set(info.pids[: info.listed]) if ok else set()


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
