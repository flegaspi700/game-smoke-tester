"""Throwaway spike for S1.5.3: can a Game Pass game be put in a kill-on-close job?

  assign   Launch the first game in games.toml (no model calls), create a job
           object with JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE, add the game's process
           to it, then exit abruptly (os._exit) without closing anything, as a
           killed tester would: Windows closes the job handle, which should end
           the game. Prints the game's process ID first.
  alive    Report whether that process ID is still running.

Run from the repo root: PYTHONPATH=. uv run python spikes/S1.5.3-kill-on-close/check.py assign
The app never imports this.
"""

import ctypes
import os
import sys
from ctypes import wintypes
from pathlib import Path

import psutil

from game_smoke_tester.config import load_config
from game_smoke_tester.launcher import launch

PROCESS_SET_QUOTA = 0x0100
PROCESS_TERMINATE = 0x0001
JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000


class IoCounters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in (
        "read_ops", "write_ops", "other_ops", "read_bytes", "write_bytes", "other_bytes",
    )]  # fmt: skip


class BasicLimits(ctypes.Structure):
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
    _fields_ = [
        ("basic", BasicLimits),
        ("io", IoCounters),
        ("process_memory_limit", ctypes.c_size_t),
        ("job_memory_limit", ctypes.c_size_t),
        ("peak_process_memory_used", ctypes.c_size_t),
        ("peak_job_memory_used", ctypes.c_size_t),
    ]


kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.CreateJobObjectW.restype = wintypes.HANDLE
kernel32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
kernel32.SetInformationJobObject.argtypes = [
    wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD,
]  # fmt: skip
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]


def assign() -> None:
    game = load_config(Path("games.toml")).games[0]
    launched = launch(game)
    print(f"game process {launched.pid} ({psutil.Process(launched.pid).name()})", flush=True)
    job = kernel32.CreateJobObjectW(None, None)
    limits = ExtendedLimits()
    limits.basic.limit_flags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    ok = kernel32.SetInformationJobObject(
        job, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION, ctypes.byref(limits), ctypes.sizeof(limits)
    )
    print(f"job created: {bool(job)}, kill-on-close set: {bool(ok)}", flush=True)
    handle = kernel32.OpenProcess(PROCESS_SET_QUOTA | PROCESS_TERMINATE, False, launched.pid)
    opened_error = ctypes.get_last_error()
    assigned = bool(handle) and bool(kernel32.AssignProcessToJobObject(job, handle))
    print(
        f"process opened: {bool(handle)} (error {opened_error}), "
        f"added to job: {assigned} (error {ctypes.get_last_error()})",
        flush=True,
    )
    if not assigned:
        print("not added: closing the game the normal way", flush=True)
        from game_smoke_tester.launcher import close

        close(launched)
        return
    print("exiting abruptly now, as a killed tester would", flush=True)
    os._exit(9)


def alive(pid: int) -> None:
    print(f"process {pid} running: {psutil.pid_exists(pid)}")


if __name__ == "__main__":
    if sys.argv[1] == "assign":
        assign()
    else:
        alive(int(sys.argv[2]))
