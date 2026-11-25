"""Integration tests for game_smoke_tester.launcher against the stand-in game.

S1.2.2: launch a game and find its window. S1.2.3: close it.
Each test tags its stand-in processes so it can check, and clean up, exactly
the processes it caused.
"""

import ctypes
import inspect
import re
import sys
import time
import uuid
from ctypes import wintypes
from pathlib import Path

import psutil
import pytest

from game_smoke_tester.config import GameConfig
from game_smoke_tester.launcher import CloseResult, LaunchError, close, launch
from tests.tagged import end_tagged, tagged_processes

STAND_IN_GAME = Path(__file__).parent / "stand_in_game.py"
user32 = ctypes.WinDLL("user32")


@pytest.fixture
def tag():
    """A unique tag for this test's stand-in processes; ends any left running afterwards."""
    value = uuid.uuid4().hex
    yield value
    end_tagged(value)


def left_running(tag: str, wait_s: float = 5) -> list[psutil.Process]:
    """This test's processes still running after giving them wait_s to finish exiting.

    A launcher in the chain (the venv's python.exe) exits a moment after the
    game, so checking the instant close() returns made tests flaky (B1).
    """
    _, alive = psutil.wait_procs(tagged_processes(tag), timeout=wait_s)
    return alive


def stand_in(tag: str, *options: str, process: str | None = None) -> GameConfig:
    command = [sys.executable, str(STAND_IN_GAME), "--tag", tag, *options]
    return GameConfig(name="Stand-in game", app_id=None, command=command, process=process)


def window_pid(hwnd: int) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
    return pid.value


# --- S1.2.2 AC1: process and main window returned within the timeout ---


def test_launch_returns_the_games_process_and_its_visible_window(tag):
    """S1.2.2 AC1"""
    game = launch(stand_in(tag), timeout_s=30)

    assert tag in psutil.Process(game.pid).cmdline()
    assert user32.IsWindowVisible(wintypes.HWND(game.hwnd))
    assert window_pid(game.hwnd) == game.pid
    assert game.name == "Stand-in game"


def test_launch_through_a_helper_returns_the_real_game_not_the_helper(tag):
    """S1.2.2 AC1 (a launcher process that starts the game and exits, like Game Pass)"""
    game = launch(stand_in(tag, "--via-helper"), timeout_s=30)

    assert "--via-helper" not in psutil.Process(game.pid).cmdline()
    assert window_pid(game.hwnd) == game.pid


def test_launch_waits_for_a_window_that_opens_late(tag):
    """S1.2.2 AC1 (window shows a few seconds after the process starts)"""
    game = launch(stand_in(tag, "--window-delay", "3"), timeout_s=30)

    assert window_pid(game.hwnd) == game.pid


# --- S1.2.2 AC3: launch fails with the reason, nothing left running ---


def test_launch_target_that_does_not_exist_fails_with_the_reason(tag):
    """S1.2.2 AC3 (launch target doesn't exist)"""
    game = GameConfig(name="Ghost", app_id=None, command=[f"no_such_game_{tag}.exe"], process=None)

    with pytest.raises(LaunchError, match=r"Ghost.*not found"):
        launch(game, timeout_s=5)


@pytest.mark.parametrize("options", [["--no-window"], ["--via-helper", "--no-window"]])
def test_no_window_before_timeout_fails_and_ends_what_it_started(tag, options):
    """S1.2.2 AC3 (no window before the timeout; nothing it started is left running)"""
    with pytest.raises(LaunchError, match=r"Stand-in game.*no window.*3 s"):
        launch(stand_in(tag, *options), timeout_s=3)

    assert left_running(tag) == []


def test_timeout_says_which_launch_processes_were_running_and_that_none_had_a_window(tag):
    """B4 (a launch timeout says what the game was doing: running, with no window)"""
    with pytest.raises(LaunchError) as failed:
        launch(stand_in(tag, "--no-window"), timeout_s=3)

    assert re.search(r"At the timeout: \d+ processes? running \(python\.exe \d+", str(failed.value))
    assert "no visible windows" in str(failed.value)


def test_timeout_says_when_every_launch_process_had_already_exited(tag):
    """B4 (a launch timeout says what the game was doing: already exited)"""
    with pytest.raises(LaunchError) as failed:
        launch(stand_in(tag, "--no-window", "--exit-after", "1"), timeout_s=3)

    assert "At the timeout: no process from the launch was running" in str(failed.value)


def test_timeout_names_a_window_that_appeared_but_did_not_settle(tag):
    """B4 (a launch timeout says what the game was doing: a window that never settled)"""
    with pytest.raises(LaunchError) as failed:
        launch(stand_in(tag, "--window-delay", "1"), timeout_s=3)

    assert re.search(r"windows: 'Stand-in game' \d+x\d+", str(failed.value))
    assert left_running(tag) == []


def test_game_whose_process_is_already_running_is_not_launched(tag):
    """S1.2.2 AC3 (edge: the named process is already running, so it can't be told apart)"""
    running = Path(sys.executable).name  # this test's own Python

    with pytest.raises(LaunchError, match=rf"{running} is already running"):
        launch(stand_in(tag, process=running), timeout_s=5)

    assert left_running(tag) == []


# --- S1.2.3 AC1: asked to close, exits within 15 s ---


def test_close_asks_the_game_to_close_and_it_exits(tag):
    """S1.2.3 AC1"""
    game = launch(stand_in(tag), timeout_s=30)

    result = close(game)

    assert result == CloseResult(forced=False, already_exited=False)
    assert not psutil.pid_exists(game.pid)
    assert left_running(tag) == []


def test_close_waits_15_s_by_default():
    """S1.2.3 AC1 and AC2 (the 15 s limit)"""
    assert inspect.signature(close).parameters["timeout_s"].default == 15


# --- S1.2.3 AC2: a game that ignores the request is ended, and that's noted ---


@pytest.mark.parametrize("options", [["--ignore-close"], ["--via-helper", "--ignore-close"]])
def test_game_that_ignores_close_is_ended_and_noted_as_forced(tag, options):
    """S1.2.3 AC2 (the time limit is shortened to 2 s to keep the test fast)"""
    game = launch(stand_in(tag, *options), timeout_s=30)

    result = close(game, timeout_s=2)

    assert result == CloseResult(forced=True, already_exited=False)
    assert left_running(tag) == []


# --- S1.2.3 AC3: closing a game that has already exited ---


def test_closing_a_game_that_already_exited_succeeds(tag):
    """S1.2.3 AC3"""
    game = launch(stand_in(tag, "--exit-after", "5"), timeout_s=30)
    psutil.Process(game.pid).wait(timeout=10)

    result = close(game)

    assert result == CloseResult(forced=False, already_exited=True)


def test_ctrl_c_while_launching_ends_what_the_launch_started(tag, monkeypatch):
    """S1.5.2 AC1 (edge: Ctrl+C before the window is found; the game is still closed)"""
    from game_smoke_tester import launcher

    def interrupted(pids):
        raise KeyboardInterrupt

    monkeypatch.setattr(launcher, "largest_window", interrupted)

    with pytest.raises(KeyboardInterrupt):
        launch(stand_in(tag), timeout_s=30)

    assert left_running(tag) == []


# --- S1.5.3: the game is ended even if the tester is killed outright ---


def test_killing_the_tester_outright_ends_the_game_within_5_seconds(tag):
    """S1.5.3 AC1 (a command launch; the tester killed as Task Manager would)"""
    import subprocess

    repo = Path(__file__).parent.parent
    tester = subprocess.Popen(
        [sys.executable, "-m", "tests.launch_and_wait", tag],
        cwd=repo,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        line = tester.stdout.readline().split()
        assert len(line) == 2, f"the stand-in tester didn't launch the game: {line}"
        tester_pid, game_pid = int(line[0]), int(line[1])
        assert psutil.pid_exists(game_pid)

        psutil.Process(tester_pid).kill()  # TerminateProcess: no cleanup code runs

        assert left_running(tag, wait_s=5) == []
    finally:
        tester.kill()
        tester.wait(timeout=10)
        tester.stdout.close()


def test_a_process_added_to_a_launch_job_ends_when_the_job_closes(tag):
    """S1.5.3 AC2 (the Game Pass path: a game started outside the tester, added once found)"""
    import subprocess

    from game_smoke_tester.launcher import Job

    game = subprocess.Popen([sys.executable, str(STAND_IN_GAME), "--no-window", "--tag", tag])
    try:
        deadline = time.monotonic() + 10
        while len(tagged_processes(tag)) < 2 and time.monotonic() < deadline:
            time.sleep(0.1)  # the venv's python.exe starts the real one
        # The game is the real python.exe, the one whose parent (the venv's) is tagged too. Only
        # it is added, as the Game Pass path adds only the game's exe: a process already in
        # another job (the venv launcher's) can join only an empty job, which nests inside it.
        tagged = tagged_processes(tag)
        tagged_pids = {process.pid for process in tagged}
        [game_process] = [p for p in tagged if p.ppid() in tagged_pids]
        job = Job()
        assert job.add(game_process.pid), f"couldn't add {game_process.pid} to the job"

        job.close()  # as Windows does when the tester dies

        assert left_running(tag, wait_s=5) == []
    finally:
        game.kill()
        game.wait(timeout=10)


def test_the_game_keeps_running_after_launch_returns(tag):
    """S1.5.3 (edge: the job stays open for the session, so launching doesn't end the game)"""
    launched = launch(stand_in(tag), timeout_s=30)
    try:
        time.sleep(1)
        assert psutil.pid_exists(launched.pid) and launched.job is not None
    finally:
        close(launched, timeout_s=5)
