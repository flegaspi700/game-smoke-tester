"""Test helper: a stand-in for the run command that only writes down how it was started.

`python -m tests.record_run <the run command's arguments>` makes a run folder
in --runs-dir as the run command would, writes its arguments there as
args.json, then waits for its --stop-file (or --wait-s seconds, 30 by
default) and writes a result line. The panel's tests use it to check what the
panel asks the run command for, without running a game. Built for F5.2.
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
    lines = [{"type": "meta", "game": "Recorded"}, result]
    text = "".join(json.dumps(line) + "\n" for line in lines)
    (game / "run_log.jsonl").write_text(text, encoding="utf-8")
