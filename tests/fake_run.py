"""Test helper: the run command with the fake model, as the panel starts it in tests.

`python -m tests.fake_run <the run command's arguments>` runs
game_smoke_tester.run.main() with tests/run_helpers.FakeDecider instead of
the real model; everything else (the stand-in game, capture, the virtual pad,
the run folder, the stop file) is real. The panel's tests pass it as the
panel's run command (tests/fake_panel.py). Built for F5.2.
"""

import sys

from game_smoke_tester.run import main
from tests.run_helpers import FakeDecider

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], make_decider=FakeDecider))
