"""F1.2 acceptance test: launch a game from the config, find its window, close it.

Turns F1.2's Done when line into one end-to-end check of the launcher
against the stand-in game (tests/stand_in_game.py). Built for F1.2.
"""

import sys
from pathlib import Path

import psutil
import pytest

STAND_IN_GAME = Path(__file__).parent / "stand_in_game.py"


@pytest.mark.xfail(reason="F1.2 in progress: passes once S1.2.3 is done", strict=True)
def test_config_game_launches_finds_window_and_closes_leaving_no_process(tmp_path):
    """F1.2 Done when: given a config listing one game, the launcher starts it,
    finds its window within the launch timeout, and closes it, leaving no game
    process running."""
    from game_smoke_tester.config import load_config
    from game_smoke_tester.launcher import close, launch

    config_file = tmp_path / "games.toml"
    config_file.write_text(
        f"[[games]]\nname = \"Stand-in game\"\ncommand = ['{sys.executable}', '{STAND_IN_GAME}']\n",
        encoding="utf-8",
    )

    run = load_config(config_file)
    game = launch(run.games[0], timeout_s=30)
    assert psutil.Process(game.pid).is_running()
    assert game.hwnd != 0

    close(game)

    assert not psutil.pid_exists(game.pid)
