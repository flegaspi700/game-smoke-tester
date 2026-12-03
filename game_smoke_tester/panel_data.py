"""What the control panel shows, read from games.toml and the run folders: each game with
its last result, and the past runs, newest first.

Plain functions with no web code: panel.py's routes call them and send what they
return as JSON. A game's verdict is worked out by report.py's own read_games() and
verdict(), so the panel and the report always agree. Design: docs/design/F5.1.md.

The live feed (live_feed) reads a run's game run logs as the run writes them, and
turns the lines after a given point into entries the page shows as they are: the
wording (times, actions, issues) is report.py's, worked out here and not in the
page, so it's tested and the page only sets text.

While a call line has no step line after it, the model is being asked:
calling_for_s counts from when that line was written (the log file's last
change), so a refreshed page shows the right time too. The API key is
replaced in everything the feed gives, as the run log already does, in case
an older log has it.

Built for S5.1.2; the live feed for S5.3.1; model calls (calling_for_s, the
reply, the retry label, the key replaced) for S5.3.2.
"""

import json
import os
import re
import time
from pathlib import Path

from game_smoke_tester.config import ConfigError, load_config
from game_smoke_tester.report import (
    GAME_FOLDER,
    REPORT_FILE,
    RUN_LOG_FILE,
    GameReport,
    clock_time,
    describe_issue,
    describe_step_actions,
    read_games,
)
from game_smoke_tester.run_log import REDACTED
from game_smoke_tester.vision import API_KEY_VARIABLE

# The run command's folder names: runs/<YYYYMMDD-HHMMSS>, with -2, -3... for a second
# run started in the same second (run.make_run_folder). Spike folders don't match.
RUN_FOLDER = re.compile(r"^(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)\d\d(-\d+)?$")


def games_answer(config_path: Path, runs_dir: Path) -> dict:
    """The /api/games answer: {"games": [{"name", "last"}], "cost_cap_usd"}, where last is
    the game's newest finished result (or None), or {"games": [], "error"} saying how to
    fix a missing or bad config (S5.1.2 AC2)."""
    if not config_path.exists():
        return {
            "games": [],
            "error": f"No games config at {config_path}: copy games.example.toml to "
            "games.toml and list your games in it",
        }
    try:
        config = load_config(config_path)
    except ConfigError as error:
        return {"games": [], "error": f"Bad games config: {error}"}
    last = last_results(runs_dir)
    return {
        "games": [{"name": game.name, "last": last.get(game.name)} for game in config.games],
        "cost_cap_usd": config.cost_cap_usd,
    }


def last_results(runs_dir: Path) -> dict[str, dict]:
    """Each game name's newest finished result: its verdict, the run's date, its cost and
    a link to its section of the report (None if the run has no report). A game
    with no result line yet (a run still going or cut short) is passed over."""
    found: dict[str, dict] = {}
    for folder in run_folders(runs_dir):  # newest first, so the first one found wins
        report = report_link(folder)
        for number, game in enumerate(read_games(folder), start=1):
            if game.name in found or not game.result:
                continue
            found[game.name] = {
                "verdict": game.verdict.level,
                "reason": game.verdict.reason,
                "date": started(folder),
                "cost_usd": game.result.get("spent_usd", 0.0),
                "report": f"{report}#game-{number}" if report else None,
            }
    return found


def list_runs(runs_dir: Path) -> list[dict]:
    """The past runs, newest first: folder, start time, each game's verdict, the run's
    model spend and its report link (None until the report is built)."""
    runs = []
    for folder in run_folders(runs_dir):
        games = read_games(folder)
        runs.append(
            {
                "folder": folder.name,
                "started": started(folder),
                "games": [{"name": game.name, "verdict": game.verdict.level} for game in games],
                "cost_usd": spent_usd(games),
                "report": report_link(folder),
            }
        )
    return runs


def run_folders(runs_dir: Path) -> list[Path]:
    """The run command's folders in runs_dir, newest first; none if it doesn't exist yet."""
    if not runs_dir.is_dir():
        return []
    folders = [f for f in runs_dir.iterdir() if f.is_dir() and RUN_FOLDER.match(f.name)]
    return sorted(folders, key=run_order, reverse=True)


def run_order(folder: Path) -> tuple[str, int]:
    """Sort key: the time, then the -2, -3... of runs started in the same second."""
    stamp = folder.name[:15]  # YYYYMMDD-HHMMSS
    same_second = folder.name[16:]  # "2" in 20261130-145601-2, else ""
    return stamp, int(same_second) if same_second else 1


def started(folder: Path) -> str:
    """ "2026-11-30 14:56" from a run folder named 20261130-145601."""
    year, month, day, hour, minute, _ = RUN_FOLDER.match(folder.name).groups()
    return f"{year}-{month}-{day} {hour}:{minute}"


def report_link(folder: Path) -> str | None:
    """The panel's address of the run's report, if it has been built."""
    if not (folder / REPORT_FILE).exists():
        return None
    return f"/runs/{folder.name}/{REPORT_FILE}"


def spent_usd(games: list[GameReport]) -> float:
    """The run's model spend: the sum of its games' own (as the report adds it, B10)."""
    return round(sum(game.result.get("spent_usd", 0.0) for game in games), 4)


MAX_LIVE_ENTRIES = 200  # S5.3.1 AC3: the page keeps no more, so it stays quick at 500 steps


def live_feed(run_folder: Path, after: int) -> dict:
    """The run's entries from line number after on, numbering the lines of all its game
    run logs in game order: {"entries", "next" (the number to ask from next time),
    "earlier" (entries left out to keep at most MAX_LIVE_ENTRIES), "game" (the game
    being played), "calling_for_s"}. A line still being written waits for the next
    call."""
    lines = []
    for folder in game_folders(run_folder):
        lines += [(folder, line) for line in whole_lines(folder / RUN_LOG_FILE)]
    names: dict[Path, str] = {}
    entries = []
    for number, (folder, line) in enumerate(lines):
        if line.get("type") == "meta":
            names[folder] = line.get("game") or folder.name
        if number < after:
            continue
        name = names.get(folder, folder.name)
        entry = live_entry(line, number, name, folder, run_folder)
        if entry is not None:
            entries.append(entry)
    earlier = max(0, len(entries) - MAX_LIVE_ENTRIES)
    return redacted(
        {
            "entries": entries[earlier:],
            "next": len(lines),
            "earlier": earlier,
            "game": names.get(lines[-1][0]) if lines else None,
            "calling_for_s": calling_for_s(lines),
        }
    )


def calling_for_s(lines: list[tuple[Path, dict]]) -> float | None:
    """How long the model has been asked, if the last game's newest call line has no step
    (or result) line after it yet; None otherwise."""
    if not lines:
        return None
    folder = lines[-1][0]
    for _, line in reversed([pair for pair in lines if pair[0] == folder]):
        kind = line.get("type")
        if kind in ("step", "result"):
            return None
        if kind == "call":
            changed = (folder / RUN_LOG_FILE).stat().st_mtime
            return round(max(0.0, time.time() - changed), 1)
    return None


def redacted(answer: dict) -> dict:
    """answer with the API key replaced wherever it appears (NFR4, S5.3.2 AC3)."""
    secret = os.environ.get(API_KEY_VARIABLE)
    if not secret:
        return answer
    return json.loads(json.dumps(answer).replace(secret, REDACTED))


def game_folders(run_folder: Path) -> list[Path]:
    """The run's game folders (1-<slug>, 2-<slug>...), in game order."""
    if not run_folder.is_dir():
        return []
    folders = [f for f in run_folder.iterdir() if f.is_dir() and GAME_FOLDER.match(f.name)]
    return sorted(folders, key=lambda f: int(f.name.split("-", 1)[0]))


def whole_lines(path: Path) -> list[dict]:
    """A run log's complete lines. The last one, if it has no line end yet, is still being
    written, so it's left for the next read."""
    if not path.exists():
        return []
    *complete, _unfinished = path.read_text(encoding="utf-8").split("\n")
    lines = []
    for text in complete:
        try:
            lines.append(json.loads(text))
        except json.JSONDecodeError:
            break  # a damaged log: show what came before
    return lines


def live_entry(line: dict, number: int, game: str, folder: Path, run_folder: Path) -> dict | None:
    """One run-log line as the page shows it, or None for lines it doesn't show (the FPS
    lines, which the report charts)."""
    kind = line.get("type")
    if kind == "meta":
        game_number = int(folder.name.split("-", 1)[0])
        return {"kind": "game", "line": number, "text": f"Game {game_number}: {game}"}
    if kind == "step":
        return {
            "kind": "step",
            "line": number,
            "time": clock_time(line.get("at_s", 0)),
            "screen": line.get("screen_type", ""),
            "action": describe_step_actions(line),
            "reason": line.get("reason", ""),
            "cost": f"${line.get('cost_usd', 0):.3f}",
            "screenshot": screenshot_link(line.get("screenshot_file"), folder, run_folder),
            "problems": step_problems(line),
            "reply": line.get("reply"),
        }
    if kind == "issue":
        return {"kind": "issue", "line": number, "text": describe_issue(line)}
    if kind == "note":
        return {"kind": "note", "line": number, "text": line.get("text", "")}
    if kind == "result":
        calls = line.get("calls", 0)
        text = (
            f"{game}: {line.get('outcome', '')} (${line.get('spent_usd', 0):.3f}, "
            f"{calls} model call{'s' if calls != 1 else ''})"
        )
        return {"kind": "result", "line": number, "text": text}
    return None


def screenshot_link(name: str | None, folder: Path, run_folder: Path) -> str | None:
    """The panel's address of a step's screenshot; None if there's none, or the name isn't
    a plain file name in the game's folder."""
    if not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    return f"/runs/{run_folder.name}/{folder.name}/{name}"


def step_problems(line: dict) -> list[str]:
    """What went wrong at a step, as the page labels it."""
    problems = []
    if line.get("retried"):
        problems.append(f"The model call timed out and was made again: {line['retried']}")
    if line.get("problem"):
        problems.append(line["problem"])
    if line.get("dropped"):
        problems.append(f"Left out of the plan: {line['dropped']}")
    return problems
