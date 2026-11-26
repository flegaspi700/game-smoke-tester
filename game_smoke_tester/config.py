"""Load and check the games config: which games a run tests, and with what settings.

The run command (F1.5) calls load_config() once at the start of a run, and the
launcher (launcher.py) starts each GameConfig it returns. The file is TOML
(decisions 2026-11-24); its format is in docs/design/F1.2.md and
games.example.toml. Every problem is a ConfigError that names the file, the
game when the problem belongs to one, and the field.

Built for S1.2.1; play_hint for S1.7.1 (docs/design/F1.7.md).
"""

import math
import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PLAY_TIME_MIN = 3
DEFAULT_MENU_TIMEOUT_MIN = 5
DEFAULT_COST_CAP_USD = 2.0
PLAY_HINT_MAX_CHARS = 500  # S1.7.1 AC3: a few sentences, so the prompt stays small

RUN_KEYS = {"games", "cost_cap_usd"}
GAME_KEYS = {
    "name",
    "app_id",
    "command",
    "process",
    "play_time_min",
    "menu_timeout_min",
    "play_hint",
}


class ConfigError(Exception):
    """The games config can't be used. The message says where and why."""


@dataclass(frozen=True)
class GameConfig:
    """One game to test. Exactly one of app_id (a Store app) or command is set."""

    name: str
    app_id: str | None  # "PackageFamilyName!AppId", as Get-StartApps lists it
    command: list[str] | None  # a program and its arguments (the stand-in game)
    process: str | None  # the game's exe name; required with app_id
    play_time_min: float = DEFAULT_PLAY_TIME_MIN
    menu_timeout_min: float = DEFAULT_MENU_TIMEOUT_MIN
    play_hint: str | None = None  # what this game's objectives look like (S1.7.1)


@dataclass(frozen=True)
class RunConfig:
    """Everything a run needs from the config file."""

    games: list[GameConfig]
    cost_cap_usd: float = DEFAULT_COST_CAP_USD


def load_config(path: Path) -> RunConfig:
    """Read the games config at path, fill in defaults, and check every field.

    Raises ConfigError naming the file and the problem.
    """
    try:
        with open(path, "rb") as file:
            data = tomllib.load(file)
    except FileNotFoundError:
        raise ConfigError(f"{path}: file not found") from None
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"{path}: not valid TOML ({error})") from None

    where = str(path)
    check_known_keys(data, RUN_KEYS, where)
    cost_cap_usd = positive_number(data, "cost_cap_usd", DEFAULT_COST_CAP_USD, where)

    tables = data.get("games", [])
    if not isinstance(tables, list) or not tables:
        raise ConfigError(f"{path}: no games listed (add a [[games]] table)")
    games = [parse_game(table, number, path) for number, table in enumerate(tables, start=1)]
    return RunConfig(games=games, cost_cap_usd=cost_cap_usd)


def parse_game(table: dict, number: int, path: Path) -> GameConfig:
    """Check one [[games]] table. number is its 1-based position, used until it has a name."""
    name = table.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ConfigError(f"{path}: game {number}: name is missing or empty")
    where = f"{path}: game '{name}'"
    check_known_keys(table, GAME_KEYS, where)

    app_id = optional_text(table, "app_id", where)
    process = optional_text(table, "process", where)
    command = table.get("command")
    if app_id is None and command is None:
        raise ConfigError(f"{where}: needs app_id or command")
    if app_id is not None and command is not None:
        raise ConfigError(f"{where}: needs only one of app_id or command")
    if app_id is not None and process is None:
        raise ConfigError(f"{where}: process (the game's exe name) is required with app_id")
    if command is not None and not is_command(command):
        raise ConfigError(f"{where}: command must be a non-empty list of non-empty strings")

    return GameConfig(
        name=name,
        app_id=app_id,
        command=command,
        process=process,
        play_time_min=positive_number(table, "play_time_min", DEFAULT_PLAY_TIME_MIN, where),
        menu_timeout_min=positive_number(
            table, "menu_timeout_min", DEFAULT_MENU_TIMEOUT_MIN, where
        ),
        play_hint=play_hint(table, where),
    )


def check_known_keys(table: dict, known: set[str], where: str) -> None:
    unknown = sorted(set(table) - known)
    if unknown:
        raise ConfigError(f"{where}: unknown key(s): {', '.join(unknown)}")


def optional_text(table: dict, key: str, where: str) -> str | None:
    value = table.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{where}: {key} must be non-empty text")
    return value


def play_hint(table: dict, where: str) -> str | None:
    """The game's play_hint: None when absent, else non-empty text of at most 500 characters."""
    value = table.get("play_hint")
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip() or len(value) > PLAY_HINT_MAX_CHARS:
        raise ConfigError(
            f"{where}: play_hint must be non-empty text of at most {PLAY_HINT_MAX_CHARS} characters"
        )
    return value


def positive_number(table: dict, key: str, default: float, where: str) -> float:
    """The value of key as a finite number above 0, or default when it's absent."""
    value = table.get(key, default)
    # bool is a subclass of int in Python, so rule it out first.
    is_number = isinstance(value, int | float) and not isinstance(value, bool)
    if not is_number or not math.isfinite(value) or value <= 0:
        raise ConfigError(f"{where}: {key} must be a number greater than 0 (got {value!r})")
    return value


def is_command(value: object) -> bool:
    return (
        isinstance(value, list)
        and len(value) > 0
        and all(isinstance(part, str) and part.strip() for part in value)
    )
