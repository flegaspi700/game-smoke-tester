"""Tests for game_smoke_tester.config: loading and checking the games config (S1.2.1)."""

from pathlib import Path

import pytest

from game_smoke_tester.config import (
    PLAY_HINT_MAX_CHARS,
    ConfigError,
    GameConfig,
    RunConfig,
    load_config,
)

APP_GAME = """
[[games]]
name = "South of Midnight"
app_id = "Microsoft.XGSMidnight_8wekyb3d8bbwe!AppUE4GameShipping"
process = "SouthOfMidnight.exe"
"""


def write_config(tmp_path, text):
    path = tmp_path / "games.toml"
    path.write_text(text, encoding="utf-8")
    return path


# --- AC1: a valid game, with defaults filled in ---


def test_app_game_gets_default_play_time_menu_timeout_and_cost_cap(tmp_path):
    """S1.2.1 AC1"""
    run = load_config(write_config(tmp_path, APP_GAME))

    assert run == RunConfig(
        games=[
            GameConfig(
                name="South of Midnight",
                app_id="Microsoft.XGSMidnight_8wekyb3d8bbwe!AppUE4GameShipping",
                command=None,
                process="SouthOfMidnight.exe",
                play_time_min=3,
                menu_timeout_min=5,
            )
        ],
        cost_cap_usd=2.0,
    )


def test_command_game_with_its_own_play_time_and_menu_timeout(tmp_path):
    """S1.2.1 AC1"""
    text = """
cost_cap_usd = 0.5

[[games]]
name = "Stand-in game"
command = ["python", "tests/stand_in_game.py"]
play_time_min = 0.5
menu_timeout_min = 2
"""
    run = load_config(write_config(tmp_path, text))

    assert run.cost_cap_usd == 0.5
    game = run.games[0]
    assert game.command == ["python", "tests/stand_in_game.py"]
    assert game.app_id is None
    assert game.process is None
    assert game.play_time_min == 0.5
    assert game.menu_timeout_min == 2


def test_five_games_load_in_order(tmp_path):
    """S1.2.1 AC1 (largest realistic input: Phase 2 runs 3 to 5 games)"""
    text = "".join(f'[[games]]\nname = "Game {n}"\ncommand = ["game{n}.exe"]\n' for n in range(5))
    run = load_config(write_config(tmp_path, text))

    assert [g.name for g in run.games] == [f"Game {n}" for n in range(5)]


# --- AC2: missing file, no games, missing name or launch target ---


def test_missing_file_fails_naming_the_file(tmp_path):
    """S1.2.1 AC2"""
    path = tmp_path / "nope.toml"
    with pytest.raises(ConfigError, match=r"nope\.toml.*not found"):
        load_config(path)


@pytest.mark.parametrize("text", ["", "cost_cap_usd = 2.0\n", "games = []\n"])
def test_no_games_fails_naming_the_file(tmp_path, text):
    """S1.2.1 AC2 (empty game list)"""
    with pytest.raises(ConfigError, match=r"games\.toml.*no games"):
        load_config(write_config(tmp_path, text))


@pytest.mark.parametrize("name_line", ["", 'name = ""\n', 'name = "  "\n'])
def test_game_with_no_name_fails(tmp_path, name_line):
    """S1.2.1 AC2 (no name)"""
    text = f'[[games]]\n{name_line}command = ["game.exe"]\n'
    with pytest.raises(ConfigError, match=r"games\.toml.*game 1.*name"):
        load_config(write_config(tmp_path, text))


def test_game_with_no_launch_target_fails_naming_it(tmp_path):
    """S1.2.1 AC2 (no launch target)"""
    text = '[[games]]\nname = "Lost Game"\n'
    with pytest.raises(ConfigError, match=r"games\.toml.*Lost Game.*app_id or command"):
        load_config(write_config(tmp_path, text))


def test_game_with_app_id_but_no_process_fails(tmp_path):
    """S1.2.1 AC2 (app ID but no process name)"""
    text = '[[games]]\nname = "South of Midnight"\napp_id = "Pkg_abc!App"\n'
    with pytest.raises(ConfigError, match=r"games\.toml.*South of Midnight.*process"):
        load_config(write_config(tmp_path, text))


def test_game_with_both_app_id_and_command_fails(tmp_path):
    """S1.2.1 AC2 (edge: two launch targets)"""
    text = '[[games]]\nname = "Both"\napp_id = "P!A"\nprocess = "a.exe"\ncommand = ["a.exe"]\n'
    with pytest.raises(ConfigError, match=r"Both.*only one of app_id or command"):
        load_config(write_config(tmp_path, text))


@pytest.mark.parametrize("command", ["[]", '"game.exe"', "[1, 2]", '["game.exe", ""]'])
def test_command_that_is_not_a_list_of_strings_fails(tmp_path, command):
    """S1.2.1 AC2 (edge: unusable launch target)"""
    text = f'[[games]]\nname = "Bad"\ncommand = {command}\n'
    with pytest.raises(ConfigError, match=r"Bad.*command"):
        load_config(write_config(tmp_path, text))


def test_unknown_key_fails_naming_it(tmp_path):
    """S1.2.1 AC2 (edge: a typo fails loudly)"""
    text = '[[games]]\nname = "Typo"\ncommand = ["a.exe"]\nplay_time_mins = 3\n'
    with pytest.raises(ConfigError, match=r"Typo.*unknown.*play_time_mins"):
        load_config(write_config(tmp_path, text))


def test_invalid_toml_fails_naming_the_file(tmp_path):
    """S1.2.1 AC2 (edge: not TOML at all)"""
    with pytest.raises(ConfigError, match=r"games\.toml.*not valid TOML"):
        load_config(write_config(tmp_path, "[[games]\nname = \n"))


# --- AC3: bad numbers ---


@pytest.mark.parametrize("field", ["play_time_min", "menu_timeout_min"])
@pytest.mark.parametrize("value", ["0", "-1", '"three"', "true", "nan"])
def test_bad_game_number_fails_naming_game_and_field(tmp_path, field, value):
    """S1.2.1 AC3"""
    text = f'[[games]]\nname = "Slow Game"\ncommand = ["a.exe"]\n{field} = {value}\n'
    with pytest.raises(ConfigError, match=rf"Slow Game.*{field}"):
        load_config(write_config(tmp_path, text))


@pytest.mark.parametrize("value", ["0", "-2.5", '"two"', "false", "inf"])
def test_bad_cost_cap_fails_naming_the_field(tmp_path, value):
    """S1.2.1 AC3 (the cost cap belongs to the run, not a game)"""
    text = f'cost_cap_usd = {value}\n[[games]]\nname = "G"\ncommand = ["a.exe"]\n'
    with pytest.raises(ConfigError, match=r"games\.toml.*cost_cap_usd") as error:
        load_config(write_config(tmp_path, text))
    assert "game '" not in str(error.value)


def test_example_config_loads():
    """S1.2.1 AC1 (the committed example stays valid); S1.6.4 AC2 (it lists the Phase 2 games)"""
    run = load_config(Path(__file__).parent.parent / "games.example.toml")

    assert [(g.name, g.process) for g in run.games] == [
        ("South of Midnight", "SouthOfMidnight.exe"),
        ("Hollow Knight: Silksong", "Hollow Knight Silksong.exe"),
        ("Hi-Fi RUSH", "Hi-Fi-RUSH.exe"),
        ("Vampire Survivors", "VampireSurvivors.exe"),
        ("Indiana Jones and the Great Circle", "TheGreatCircle.exe"),
    ]
    assert all(g.app_id and g.command is None for g in run.games)


# --- S1.7.1: a per-game play hint ---

HINT = "Objectives show as a white circle. Walk to one until a button prompt appears."


def test_a_games_play_hint_is_loaded_with_it(tmp_path):
    """S1.7.1 AC1 (the hint in games.toml reaches the game's config)"""
    text = f'[[games]]\nname = "Hint Game"\ncommand = ["a.exe"]\nplay_hint = "{HINT}"\n'
    run = load_config(write_config(tmp_path, text))

    assert run.games[0].play_hint == HINT


def test_a_game_with_no_hint_has_none(tmp_path):
    """S1.7.1 AC2"""
    run = load_config(write_config(tmp_path, APP_GAME))

    assert run.games[0].play_hint is None


@pytest.mark.parametrize("value", ['""', '"   "', "42", "true", '["walk"]', '"' + "x" * 501 + '"'])
def test_a_bad_play_hint_fails_naming_game_and_field(tmp_path, value):
    """S1.7.1 AC3 (empty, not text, or longer than 500 characters)"""
    text = f'[[games]]\nname = "Hint Game"\ncommand = ["a.exe"]\nplay_hint = {value}\n'
    with pytest.raises(
        ConfigError, match=r"Hint Game.*play_hint must be non-empty text of at most 500"
    ):
        load_config(write_config(tmp_path, text))


def test_a_500_character_hint_is_allowed(tmp_path):
    """S1.7.1 AC3 (edge: the longest hint allowed)"""
    hint = "x" * 500
    text = f'[[games]]\nname = "Hint Game"\ncommand = ["a.exe"]\nplay_hint = "{hint}"\n'
    run = load_config(write_config(tmp_path, text))

    assert run.games[0].play_hint == hint


def test_example_config_gives_every_game_its_hint():
    """S1.7.1 AC1 (the example carries South of Midnight's hint: S1.7.2's, plus the owner's
    rules from S1.7.5's first run; since 2026-11-30 every Phase 2 game has one, Silksong's
    and Vampire Survivors' with the owner's notes)"""
    run = load_config(Path(__file__).parent.parent / "games.example.toml")

    hints = {g.name: g.play_hint for g in run.games}
    assert hints.pop("South of Midnight") == (
        "Objectives show as a white circle. When several show, pick the one you saw first; "
        "if unsure, the nearest; then the one on the left. Walk Hazel right up to it, really "
        "close: only then does a button prompt (such as Y) appear. Then press that button. "
        "Don't press buttons at a circle until a prompt shows."
    )
    distinctive = {
        "Hollow Knight: Silksong": "hold A",
        "Hi-Fi RUSH": "outlined in green",
        "Vampire Survivors": "gems",
        "Indiana Jones and the Great Circle": "first-person",
    }
    assert set(hints) == set(distinctive)
    for name, words in distinctive.items():
        assert words in hints[name], name
        assert len(hints[name]) <= PLAY_HINT_MAX_CHARS, name
