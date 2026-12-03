"""Test helper: the panel, starting runs with a test command instead of the real one.

`python -m tests.fake_panel <run module> <the panel's arguments>` runs
game_smoke_tester.panel.main() with `python -m <run module>` as the command
it starts runs with: tests.fake_run (the real run, fake model) or
tests.record_run (writes down its arguments and waits). Built for F5.2.
"""

import sys

from game_smoke_tester.panel import main

if __name__ == "__main__":
    run_module, *panel_args = sys.argv[1:]
    sys.exit(main(panel_args, run_command=[sys.executable, "-m", run_module]))
