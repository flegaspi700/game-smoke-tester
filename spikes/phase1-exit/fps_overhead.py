"""NFR3 check (Phase 1 exit; Phase 2 adds the picture watch): what do capture, recording and
monitoring cost the game's FPS?

Launches the first game in games.toml (no model calls) and alternates
windows of WINDOW_S seconds on the title screen, PresentMon measuring
throughout: A (the game alone) and B (with the tester's window capture,
video recording, watchdog and, since Phase 2, the picture watch), as
A B A B ... A. Each B is compared with
the mean of the A windows either side of it, so a scene that drifts slowly
mostly cancels out; neighbouring A windows that disagree by more than
DRIFT_LIMIT mark that comparison unreliable. NFR3 asks that B is no more
than 10% below A. PresentMon is in every window, so its own cost isn't in
the comparison.

Run from the repo root:
  PYTHONPATH=. uv run python spikes/phase1-exit/fps_overhead.py [pairs] [window_s] [settle_s]

South of Midnight's title screen first runs at a cap of about 240 FPS (where
the tester's cost can hide), then after about 2 minutes moves to a heavier
scene at about 105 FPS that's limited by the GPU, like gameplay: settle_s
150 measures there.
The app never imports this.
"""

import sys
import time
from pathlib import Path

from game_smoke_tester.agent import PlayState, StopSignal
from game_smoke_tester.capture import WindowCapture
from game_smoke_tester.config import load_config
from game_smoke_tester.frame_rate import FrameTimeRecorder, summarise
from game_smoke_tester.launcher import close, launch
from game_smoke_tester.picture_watch import PictureWatch
from game_smoke_tester.recorder import Recorder
from game_smoke_tester.run_log import RunLog
from game_smoke_tester.watchdog import Watchdog

SETTLE_S = 20  # default: let the title screen settle after launch
DRIFT_LIMIT = 0.05  # neighbouring A windows more than 5% apart: the scene moved


def average_fps(pid: int, folder: Path, seconds: float) -> float:
    """The game's average FPS over seconds, measured with PresentMon."""
    folder.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with FrameTimeRecorder(pid, folder, started) as frame_times:
        time.sleep(seconds)
        frames = frame_times.stop()
    if frame_times.not_recorded:
        raise SystemExit(f"FPS not recorded: {frame_times.not_recorded}")
    return summarise(frames, play_from_s=0.0, play_to_s=seconds).summary["average"]


def with_tester(launched, game_name: str, folder: Path, seconds: float) -> float:
    """average_fps with the tester's capture, video recording, watchdog and picture watch
    running (the picture watch checking as during play)."""
    folder.mkdir(parents=True, exist_ok=True)
    with (
        WindowCapture(launched.hwnd) as capture,
        Recorder(capture, folder / "video.mp4") as recorder,
        RunLog(folder / "run_log.jsonl") as run_log,
    ):
        run_log.meta(game=game_name, settings={}, versions={})
        started = recorder.started or time.monotonic()
        playing = PlayState()
        playing.update(playing=True, screen_type="gameplay")
        with (
            Watchdog(launched, run_log, StopSignal(), started),
            PictureWatch(capture, run_log, playing, started),
        ):
            return average_fps(launched.pid, folder, seconds)


def main() -> int:
    pairs = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    window_s = float(sys.argv[2]) if len(sys.argv) > 2 else 15
    settle_s = float(sys.argv[3]) if len(sys.argv) > 3 else SETTLE_S
    out = Path("runs/nfr3-ab")
    game = load_config(Path("games.toml")).games[0]
    launched = launch(game)
    a_values, b_values = [], []
    try:
        time.sleep(settle_s)
        a_values.append(average_fps(launched.pid, out / "a0", window_s))
        print(f"A0 {a_values[-1]:7.1f} FPS", flush=True)
        for n in range(1, pairs + 1):
            b_values.append(with_tester(launched, game.name, out / f"b{n}", window_s))
            print(f"B{n} {b_values[-1]:7.1f} FPS  (with the tester)", flush=True)
            a_values.append(average_fps(launched.pid, out / f"a{n}", window_s))
            print(f"A{n} {a_values[-1]:7.1f} FPS", flush=True)
    finally:
        close(launched)

    costs = []
    for n, b in enumerate(b_values):
        before, after = a_values[n], a_values[n + 1]
        drift = abs(before - after) / max(before, after)
        baseline = (before + after) / 2
        cost = 100 * (baseline - b) / baseline
        reliable = drift <= DRIFT_LIMIT
        if reliable:
            costs.append(cost)
        print(
            f"pair {n + 1}: A {before:.1f}/{after:.1f} (drift {100 * drift:.1f}%), "
            f"B {b:.1f}: cost {cost:.1f}%{'' if reliable else '  (unreliable: scene moved)'}",
            flush=True,
        )
    if not costs:
        print("No reliable pair: the scene kept moving. NFR3 not measured.", flush=True)
        return 1
    mean = sum(costs) / len(costs)
    print(f"mean cost over {len(costs)} reliable pairs: {mean:.1f}%", flush=True)
    print("NFR3 met (10% or less)" if mean <= 10 else "NFR3 NOT met (over 10%)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
