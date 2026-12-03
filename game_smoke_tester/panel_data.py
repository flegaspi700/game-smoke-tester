"""What the control panel shows, read from games.toml and the run folders: each game with
its last result, and the past runs, newest first.

Plain functions with no web code: panel.py's routes call them and send what they
return as JSON. A game's verdict is worked out by report.py's own read_games() and
verdict(), so the panel and the report always agree. Design: docs/design/F5.1.md.

Built for S5.1.2.
"""

import re
from pathlib import Path

from game_smoke_tester.config import ConfigError, load_config
from game_smoke_tester.report import REPORT_FILE, GameReport, read_games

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
