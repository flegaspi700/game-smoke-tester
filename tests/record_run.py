"""Test helper: a stand-in for the run command that only writes down how it was started.

`python -m tests.record_run <the run command's arguments>` makes a run folder
in --runs-dir as the run command would, writes its arguments there as
args.json, then waits for its --stop-file (30 s at most) and adds a result line
to its game's run log, after any lines a test wrote there meanwhile to stand in
for a run's. The panel's tests use it to check what the panel asks the run
command for, and to feed the live feed, without running a game. Built for F5.2;
the live feed's lines for F5.3.
"""

import argparse
import json
import sys
import time
from pathlib import Path

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("config")
    parser.add_argument("--game", action="append", default=[])
    parser.add_argument("--play-min", type=float)
    parser.add_argument("--stop-file", type=Path)
    parser.add_argument("--runs-dir", type=Path, default=Path("runs"))
    args = parser.parse_args()
    folder = args.runs_dir / time.strftime("%Y%m%d-%H%M%S")
    game = folder / "1-recorded"
    game.mkdir(parents=True)
    (folder / "args.json").write_text(json.dumps(sys.argv[1:]), encoding="utf-8")
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline and not (args.stop_file and args.stop_file.exists()):
        time.sleep(0.1)
    result = {"type": "result", "outcome": "played", "calls": 0, "spent_usd": 0.0}
    with (game / "run_log.jsonl").open("a", encoding="utf-8", newline="\n") as run_log:
        run_log.write(json.dumps(result) + "\n")  # after the lines a test wrote meanwhile
