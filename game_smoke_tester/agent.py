"""The agent loop: get from the title screen into gameplay, then play.

The run command (F1.5) calls run_agent() once per game, after launching it
(launcher.py), with a WindowCapture on its window (capture.py), the run's
Controller (controller.py), Budget and RunLog (run_log.py), and a
StopSignal the watchdogs (F2.1) set on a crash or hang. Each step captures
the window, saves the screenshot, asks the Decider (vision.py) for an
action, logs the step and performs the action. The goal is "reach
gameplay" until the model reports gameplay twice in a row, then "play" for
the game's play time. Start and Back are refused while playing so the agent
can't pause or quit. Design: docs/design/F1.4.md.

Built for S1.4.3 and S1.4.4.
"""

import logging
import os
import platform
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from game_smoke_tester.capture import NoFrame, WindowCapture
from game_smoke_tester.config import GameConfig, RunConfig, load_config
from game_smoke_tester.controller import Action, Controller
from game_smoke_tester.launcher import close, launch
from game_smoke_tester.run_log import RunLog
from game_smoke_tester.vision import (
    API_KEY_VARIABLE,
    MODEL,
    SAFE_DEFAULT,
    AgentError,
    Decider,
    Step,
)

GAMEPLAY_READINGS_NEEDED = 2
REFUSED_WHILE_PLAYING = {"start", "back"}
SCREENSHOT_QUALITY = 80

log = logging.getLogger(__name__)


class Budget:
    """The run's model spending: calls made and dollars spent, against a cap."""

    def __init__(self, cap_usd: float):
        self.cap_usd = cap_usd
        self.calls = 0
        self.spent_usd = 0.0

    @classmethod
    def for_run(cls, run: RunConfig) -> Budget:
        """The budget for a run: its config's cost_cap_usd ($2 if the config sets none)."""
        return cls(cap_usd=run.cost_cap_usd)

    def spend(self, cost_usd: float) -> None:
        """Count one model call and what it cost."""
        self.calls += 1
        self.spent_usd += cost_usd

    @property
    def exhausted(self) -> bool:
        """True once spending has reached the cap: no more calls."""
        return self.spent_usd >= self.cap_usd


class StopSignal(threading.Event):
    """Set by a watchdog to stop the agent; reason says why ("crash", "hang")."""

    def __init__(self):
        super().__init__()
        self.reason = ""

    def set(self, reason: str = "stopped") -> None:
        self.reason = reason
        super().set()


@dataclass(frozen=True)
class AgentResult:
    """How the game's session ended."""

    outcome: str  # "played", "didn't reach gameplay", "stopped: cost cap", "agent error",
    #               "stopped: crash", "stopped: hang"
    reached_gameplay_after_s: float | None
    played_s: float


def run_agent(
    game: GameConfig,
    capture: WindowCapture,
    controller: Controller,
    budget: Budget,
    run_log: RunLog,
    stop: StopSignal,
    decider: Decider,
    clock: Callable[[], float] = time.monotonic,
) -> AgentResult:
    """Run the step loop for game until it ends; writes the steps and a result line.

    Screenshots are saved next to the run log as step_0001.jpg, step_0002.jpg...
    """
    started = clock()
    goal = "reach gameplay"
    gameplay_readings = 0
    reached_after: float | None = None
    play_started: float | None = None
    recent: list[Step] = []
    step_number = 0
    error: str | None = None

    while True:
        elapsed = clock() - started
        if stop.is_set():
            outcome = f"stopped: {stop.reason}"
            break
        if play_started is None and elapsed >= game.menu_timeout_min * 60:
            outcome = "didn't reach gameplay"
            break
        if play_started is not None and clock() - play_started >= game.play_time_min * 60:
            outcome = "played"
            break
        if budget.exhausted:
            outcome = "stopped: cost cap"
            break

        frame = capture.grab()
        if isinstance(frame, NoFrame):
            run_log.step(elapsed, "other", SAFE_DEFAULT, "", 0.0, None, f"no frame: {frame.reason}")
            controller.perform(SAFE_DEFAULT)
            continue

        step_number += 1
        screenshot_file = f"step_{step_number:04}.jpg"
        frame.save(run_log.path.parent / screenshot_file, quality=SCREENSHOT_QUALITY)
        try:
            decision = decider.decide(frame, goal, recent)
        except AgentError as failure:
            outcome, error = "agent error", str(failure)
            break
        budget.spend(decision.cost_usd)

        action, problem = decision.action, decision.problem
        if goal == "play" and is_refused_while_playing(action):
            problem = f"refused {action.button} while playing (it could pause or quit)"
            log.warning(problem)
            action = SAFE_DEFAULT
        run_log.step(
            elapsed,
            decision.screen_type,
            action,
            decision.reason,
            decision.cost_usd,
            screenshot_file,
            problem,
        )

        if goal == "reach gameplay":
            gameplay_readings = gameplay_readings + 1 if decision.screen_type == "gameplay" else 0
            if gameplay_readings >= GAMEPLAY_READINGS_NEEDED:
                reached_after = clock() - started
                goal, play_started = "play", clock()
        recent.append(Step(decision.screen_type, action, decision.reason))
        controller.perform(action)

    played_s = clock() - play_started if play_started is not None else 0.0
    result = AgentResult(outcome, reached_after, played_s)
    details = {"reached_gameplay_after_s": reached_after, "played_s": played_s}
    if error:
        details["error"] = error
    run_log.result(outcome=outcome, calls=budget.calls, spent_usd=budget.spent_usd, **details)
    return result


def is_refused_while_playing(action: Action) -> bool:
    return action.kind in ("press", "hold") and action.button in REFUSED_WHILE_PLAYING


def main() -> int:
    """Manual check (F1.4 Done when): run the agent on the first game in a config.

    Usage: uv run --env-file .env python -m game_smoke_tester.agent games.toml
    Plugs the controller in, launches the game, runs the agent, then closes the
    game. The run folder (runs/<time>-<game>/) gets the run log and screenshots.
    The run command (F1.5) replaces this.
    """
    if len(sys.argv) != 2:
        print(main.__doc__)
        return 2
    if not os.environ.get(API_KEY_VARIABLE):
        print(f"{API_KEY_VARIABLE} isn't set: use uv run --env-file .env ...")
        return 2
    config = load_config(Path(sys.argv[1]))
    game = config.games[0]
    slug = "".join(c if c.isalnum() else "-" for c in game.name.lower()).strip("-")
    run_folder = Path("runs") / f"{time.strftime('%Y%m%d-%H%M%S')}-{slug}"
    run_folder.mkdir(parents=True)
    budget = Budget.for_run(config)
    settings = {
        "play_time_min": game.play_time_min,
        "menu_timeout_min": game.menu_timeout_min,
        "cost_cap_usd": budget.cap_usd,
        "model": MODEL,
    }

    print(f"Run folder: {run_folder}")
    with Controller() as controller:  # plugged in before the game starts (F1.3 design)
        print(f"Launching {game.name} ...")
        launched = launch(game)
        try:
            with (
                WindowCapture(launched.hwnd) as capture,
                RunLog(run_folder / "run_log.jsonl") as run_log,
            ):
                run_log.meta(game.name, settings, {"python": platform.python_version()})
                print("Agent running: Ctrl+C stops it.")
                result = run_agent(
                    game, capture, controller, budget, run_log, StopSignal(), Decider()
                )
        finally:
            close(launched)

    reached = (
        f"{result.reached_gameplay_after_s:.0f} s" if result.reached_gameplay_after_s else "no"
    )
    print(f"Outcome: {result.outcome}; reached gameplay: {reached}; played {result.played_s:.0f} s")
    print(f"Model calls: {budget.calls}, spent ${budget.spent_usd:.3f} (cap ${budget.cap_usd:.2f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
