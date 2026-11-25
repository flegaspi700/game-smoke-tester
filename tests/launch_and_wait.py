"""A stand-in for the tester in S1.5.3's test: launch the stand-in game, then wait to be killed.

Run as `python -m tests.launch_and_wait <tag>` from the repo root. It
launches the stand-in game through the real launcher (tagged with <tag>,
so the test can find it), prints "<its own process ID> <the game's process
ID>" on one line, then sleeps until it's killed. It never closes the game:
that's what the test checks Windows does when this process dies.
Built for S1.5.3.
"""

import os
import sys
import time
from pathlib import Path

from game_smoke_tester.config import GameConfig
from game_smoke_tester.launcher import launch

STAND_IN_GAME = Path(__file__).parent / "stand_in_game.py"


def main() -> None:
    tag = sys.argv[1]
    game = GameConfig(
        name="Stand-in game",
        app_id=None,
        command=[sys.executable, str(STAND_IN_GAME), "--tag", tag],
        process=None,
    )
    launched = launch(game, timeout_s=30)
    print(os.getpid(), launched.pid, flush=True)
    while True:
        time.sleep(1)


if __name__ == "__main__":
    main()
