"""Test helper for the run command's end-to-end tests (test_run.py).

Writes a config that lists the stand-in game (tagged, so a test can find its
processes), and gives a FakeDecider that plays a scripted part: it reports
gameplay and waits, and can raise at a chosen step (KeyboardInterrupt for
Ctrl+C, or any error). Built for F1.5; pads_back_to moved here from
test_run.py for S1.9.2 (test_multi_game.py uses it too).
"""

import json
import sys
import time
from pathlib import Path

import psutil

from game_smoke_tester.controller import Action
from game_smoke_tester.vision import Decision
from tests.xinput import connected_slots

STAND_IN_GAME = Path(__file__).parent / "stand_in_game.py"


def write_config(
    folder: Path, tag: str, play_time_min: float = 0.1, game_args: tuple[str, ...] = ()
) -> Path:
    """A one-game config for the stand-in game, tagged with tag, with game_args added."""
    path = folder / "games.toml"
    command = [sys.executable, str(STAND_IN_GAME), *game_args, "--tag", tag]
    quoted = ", ".join(f"'{part}'" for part in command)
    path.write_text(
        "[[games]]\n"
        'name = "Stand-in game"\n'
        f"command = [{quoted}]\n"
        f"play_time_min = {play_time_min}\n"
        "menu_timeout_min = 1\n",
        encoding="utf-8",
    )
    return path


class FakeDecider:
    """Reports gameplay and asks for a 0.5 s wait; raises `raise_at_step` on that step."""

    def __init__(self, raise_at_step: tuple[int, BaseException] | None = None):
        self.raise_at_step = raise_at_step
        self.steps = 0

    def decide(self, screenshot, goal, recent, **context) -> Decision:
        self.steps += 1
        if self.raise_at_step and self.steps == self.raise_at_step[0]:
            raise self.raise_at_step[1]
        return Decision(Action(kind="wait", duration_s=0.5), "fake: keep going", "gameplay", 0.001)


def show_frame_log(path: Path) -> None:
    """Print the stand-in's --frame-log (second, frames flipped, slowest flip ms). pytest
    shows it only when the test fails: B12's diagnostic, telling a stand-in that stopped
    presenting from PresentMon missing frames it did present."""
    text = path.read_text(encoding="utf-8") if path.exists() else "(no frame log written)\n"
    print(f"Stand-in frame log ({path.name}): second, frames flipped, slowest flip ms")
    print(text, end="")


def tagged_still_running(tag: str, wait_s: float = 5) -> list[psutil.Process]:
    """This test's stand-in processes still running after wait_s to finish exiting."""
    tagged = [p for p in psutil.process_iter(["cmdline"]) if tag in (p.info["cmdline"] or [])]
    _, alive = psutil.wait_procs(tagged, timeout=wait_s)
    return alive


def run_folders(runs_dir: Path) -> list[Path]:
    return sorted(p for p in runs_dir.iterdir() if p.is_dir()) if runs_dir.exists() else []


def game_log(run_folder: Path) -> list[dict]:
    """The lines of the first game's run log in run_folder."""
    path = run_folder / "1-stand-in-game" / "run_log.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def write_games_config(
    folder: Path, tag: str, games: list[tuple[str, list[str]]], cost_cap_usd: float | None = None
) -> Path:
    """A config with several games, each (name, extra stand-in options), all tagged with tag.

    A game whose options are ["missing"] gets a command that doesn't exist.
    """
    path = folder / "games.toml"
    lines = [f"cost_cap_usd = {cost_cap_usd}\n"] if cost_cap_usd is not None else []
    for name, options in games:
        if options == ["missing"]:
            command = ["no_such_game.exe"]
        else:
            command = [sys.executable, str(STAND_IN_GAME), *options, "--tag", tag]
        quoted = ", ".join(f"'{part}'" for part in command)
        lines.append(
            "[[games]]\n"
            f'name = "{name}"\n'
            f"command = [{quoted}]\n"
            "play_time_min = 0.1\n"
            "menu_timeout_min = 1\n"
        )
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def game_logs(run_folder: Path) -> list[list[dict]]:
    """The run-log lines of every game in run_folder, in game order."""
    folders = sorted(
        (f for f in run_folder.iterdir() if f.is_dir()), key=lambda f: int(f.name.split("-")[0])
    )
    return [
        [
            json.loads(line)
            for line in (f / "run_log.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        for f in folders
    ]


def pads_back_to(before: set[int], timeout_s: float = 2) -> bool:
    """True once no XInput slot is in use beyond those in before (the run's pad is gone)."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if connected_slots() <= before:
            return True
        time.sleep(0.05)
    return False
