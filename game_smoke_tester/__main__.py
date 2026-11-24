"""Command line entry: `uv run --env-file .env python -m game_smoke_tester games.toml`.

Runs run.main(); see game_smoke_tester/run.py. Built for S1.5.1.
"""

import sys

from game_smoke_tester.run import main

sys.exit(main(sys.argv[1:]))
