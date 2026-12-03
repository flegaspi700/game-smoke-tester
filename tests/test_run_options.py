"""Tests for the run command's options for the panel: --game, --play-min and --stop-file
(run.py). Built for S5.2.1.
"""

import time

import pytest

from game_smoke_tester.config import ConfigError, GameConfig, RunConfig
from game_smoke_tester.run import EXIT_FAILED, StopFileWatch, main, select_games
from tests.panel_helpers import write_games

CONFIG = RunConfig(
    games=[
        GameConfig("Game A", None, ["a"], None, play_time_min=3),
        GameConfig("Game B", None, ["b"], None, play_time_min=2),
        GameConfig("Game C", None, ["c"], None, play_time_min=4),
    ],
    cost_cap_usd=2.5,
)


def test_no_games_named_runs_every_game_as_configured():
    """S5.2.1: the command line without --game is unchanged."""
    assert select_games(CONFIG, [], None) == CONFIG


def test_named_games_run_in_config_order():
    """S5.2.1 AC1: the picked games only, in the config's order, whatever order they came in."""
    picked = select_games(CONFIG, ["Game C", "Game A"], None)
    assert [game.name for game in picked.games] == ["Game A", "Game C"]
    assert picked.cost_cap_usd == 2.5


def test_play_min_sets_every_games_play_time():
    """S5.2.1 AC1: a demo run plays each game for --play-min minutes."""
    picked = select_games(CONFIG, ["Game B", "Game C"], 1.0)
    assert [game.play_time_min for game in picked.games] == [1.0, 1.0]
    assert picked.games[0].command == ["b"]  # everything else kept


def test_an_unknown_game_name_is_refused_with_the_names_there_are():
    """S5.2.1 (edge): a name that isn't in the config."""
    with pytest.raises(ConfigError) as error:
        select_games(CONFIG, ["Game D"], None)
    assert str(error.value) == (
        "no game named 'Game D' in the config (it has: Game A, Game B, Game C)"
    )


def test_an_unknown_game_on_the_command_line_stops_before_a_run_folder(
    tmp_path, monkeypatch, caplog
):
    """S5.2.1 (edge): the run command says so and exits 1, creating nothing."""
    monkeypatch.setenv("GEMINI_API_KEY", "AIza-test-key-not-real-123")
    config = write_games(tmp_path, ["Game A"])
    runs = tmp_path / "runs"
    code = main([str(config), "--game", "Game D"], runs_dir=runs)
    assert code == EXIT_FAILED
    assert not runs.exists()
    assert "no game named 'Game D'" in caplog.text


def test_play_min_must_be_above_zero(tmp_path, capsys):
    """S5.2.1 (edge): --play-min 0 is a usage error."""
    with pytest.raises(SystemExit):
        main([str(write_games(tmp_path, ["Game A"])), "--play-min", "0"], runs_dir=tmp_path)
    assert "--play-min" in capsys.readouterr().err


def test_the_stop_file_stops_the_run_as_ctrl_c_does(tmp_path):
    """S5.2.1 AC3: the stop file's appearing raises KeyboardInterrupt in the main thread,
    which the run command already handles as Ctrl+C (S1.5.2)."""
    stop_file = tmp_path / "stop"
    started = time.monotonic()
    with pytest.raises(KeyboardInterrupt), StopFileWatch(stop_file):
        stop_file.touch()
        while time.monotonic() - started < 5:
            time.sleep(0.05)
    assert time.monotonic() - started < 2


def test_no_stop_file_means_no_watch(tmp_path):
    """S5.2.1: without --stop-file, nothing is watched and nothing is interrupted."""
    with StopFileWatch(None):
        time.sleep(0.6)
