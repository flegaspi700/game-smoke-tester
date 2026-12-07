"""The agent loop: get from the title screen into gameplay, then play.

The run command (F1.5) calls run_agent() once per game, after launching it
(launcher.py), with a WindowCapture on its window (capture.py), the run's
Controller (controller.py), Budget and RunLog (run_log.py), and a
StopSignal the watchdogs (F2.1) set on a crash or hang. Each step captures
the window, saves the screenshot, asks the Decider (vision.py) for an
action, logs the step and performs the action. The goal is "reach
gameplay" until the model reports gameplay twice in a row, then "play" for
the game's play time. Start and Back are refused while playing so the agent
can't pause or quit. While playing, when the last 3 moves each barely changed
the screen (capture.changed_share), the next prompt says the agent seems stuck
(S1.7.4). When the session ends, on_end (if given) gets the play
period and returns fields for the result line (frame rate, F2.2). A
PlayState (if given) shares what the agent is doing (playing or not, the
last screen type, when it last sent input) with the picture watch (F2.3).
Design: docs/design/F1.4.md; on_end docs/design/F2.2.md; hint, target and
stuck docs/design/F1.7.md.

Built for S1.4.3 and S1.4.4; on_end for S2.2.1; the step's note for S1.4.6;
the game's play hint passed to the Decider for S1.7.1; the step's target for
S1.7.3; the stuck rule for S1.7.4; PlayState for S2.3.1; its screen type kept over a
failed call for B14; may_retry and a step's retry for S1.9.1; performing a move plan
for S1.10.2 (docs/design/F1.10.md); counting the run's 503s in Budget for S1.9.2.
"""

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace

from PIL import Image

from game_smoke_tester.capture import NoFrame, WindowCapture, changed_share
from game_smoke_tester.config import GameConfig, RunConfig
from game_smoke_tester.controller import Action, Controller
from game_smoke_tester.run_log import RunLog
from game_smoke_tester.vision import MAX_UNAVAILABLE, SAFE_DEFAULT, AgentError, Decider, Step

GAMEPLAY_READINGS_NEEDED = 2
REFUSED_WHILE_PLAYING = {"start", "back"}
SCREENSHOT_QUALITY = 80
STUCK_STEPS = 3  # S1.7.4 AC1
# Measured on saved runs: a stuck agent changed 0.1-7.7% of the screen per move,
# moving changed 9% or more (decisions 2026-11-26, the stuck rule).
STUCK_CHANGE_BELOW = 0.10

log = logging.getLogger(__name__)


class Budget:
    """The run's model spending: calls made and dollars spent, against a cap.

    The cap covers the whole run. start_game() marks where a game's own
    spending starts, so its result line can report game_calls and
    game_spent_usd (S1.6.1). It also counts the calls the model answered 503
    UNAVAILABLE in the run: at MAX_UNAVAILABLE the model is unavailable (S1.9.2).
    """

    def __init__(self, cap_usd: float):
        self.cap_usd = cap_usd
        self.calls = 0
        self.spent_usd = 0.0
        self.unavailable_calls = 0  # answered 503 UNAVAILABLE (S1.9.2)
        self._game_start = (0, 0.0)  # (calls, spent_usd) when the current game started

    @classmethod
    def for_run(cls, run: RunConfig) -> Budget:
        """The budget for a run: its config's cost_cap_usd ($2 if the config sets none)."""
        return cls(cap_usd=run.cost_cap_usd)

    def spend(self, cost_usd: float) -> None:
        """Count one model call and what it cost."""
        self.calls += 1
        self.spent_usd += cost_usd

    def count_unavailable(self) -> int:
        """Count one call the model answered 503; returns the run's total so far."""
        self.unavailable_calls += 1
        return self.unavailable_calls

    def start_game(self) -> None:
        """A new game starts: its own calls and spend count from here."""
        self._game_start = (self.calls, self.spent_usd)

    @property
    def game_calls(self) -> int:
        """Model calls made since the current game started."""
        return self.calls - self._game_start[0]

    @property
    def game_spent_usd(self) -> float:
        """Dollars spent since the current game started."""
        return self.spent_usd - self._game_start[1]

    @property
    def exhausted(self) -> bool:
        """True once spending has reached the cap: no more calls."""
        return self.spent_usd >= self.cap_usd

    @property
    def model_unavailable(self) -> bool:
        """True once the model has answered 503 MAX_UNAVAILABLE times in the run."""
        return self.unavailable_calls >= MAX_UNAVAILABLE


class StopSignal(threading.Event):
    """Set by a watchdog to stop the agent; reason says why ("crash", "hang")."""

    def __init__(self):
        super().__init__()
        self.reason = ""

    def set(self, reason: str = "stopped") -> None:
        self.reason = reason
        super().set()


@dataclass(frozen=True)
class PlaySnapshot:
    """What the agent is doing at one moment: playing (the "play" goal), the last screen
    type it reported, and when it last sent input (session seconds; None if not yet)."""

    playing: bool
    screen_type: str
    last_input_s: float | None


class PlayState:
    """Set by the agent loop, read by the picture watch's thread (F2.3)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._snapshot = PlaySnapshot(playing=False, screen_type="", last_input_s=None)

    def update(self, **fields) -> None:
        """Change some of playing, screen_type and last_input_s."""
        with self._lock:
            self._snapshot = replace(self._snapshot, **fields)

    def read(self) -> PlaySnapshot:
        with self._lock:
            return self._snapshot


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
    started: float | None = None,
    result_extra: dict | None = None,
    on_end: Callable[[float | None, float], dict] | None = None,
    play_state: PlayState | None = None,
) -> AgentResult:
    """Run the step loop for game until it ends; writes the steps and a result line.

    Screenshots are saved next to the run log as step_0001.jpg, step_0002.jpg...
    started is the clock() value step times count from (the video's start,
    F3.1); now if not given. result_extra is added to the result line.
    on_end, if given, is called once when the session ends, before the
    result line, with the play period in session seconds: (start, end), the
    start None if gameplay wasn't reached. The dict it returns is added to
    the result line. play_state, if given, is kept up to date for the picture
    watch (F2.3).
    """
    play_state = play_state or PlayState()  # nobody reads it, but the loop stays the same
    started = clock() if started is None else started
    goal = "reach gameplay"
    gameplay_readings = 0
    reached_after: float | None = None
    play_started: float | None = None
    recent: list[Step] = []
    step_number = 0
    error: str | None = None
    previous_frame: Image.Image | None = None
    previous_move: Action | None = None  # the last action, if it counts toward being stuck
    still_moves: list[Action] = []  # moves in a row that barely changed the screen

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
            previous_frame, previous_move, still_moves = None, None, []
            continue

        step_number += 1
        screenshot_file = f"step_{step_number:04}.jpg"
        frame.save(run_log.path.parent / screenshot_file, quality=SCREENSHOT_QUALITY)
        still_moves = still_moves_after(still_moves, previous_frame, previous_move, frame)
        stuck = still_moves[-STUCK_STEPS:] if len(still_moves) >= STUCK_STEPS else None
        run_log.call(elapsed)  # the live feed shows the call until its step line (S5.3.2)
        try:
            decision = decider.decide(
                frame,
                goal,
                recent,
                hint=game.play_hint,
                stuck=stuck,
                may_retry=lambda: not budget.exhausted,  # a retry is another call (S1.9.1)
                count_unavailable=budget.count_unavailable,  # the run's 503s (S1.9.2)
            )
        except AgentError as failure:
            outcome, error = "agent error", str(failure)
            break
        budget.spend(decision.cost_usd)

        action, problem = decision.action, decision.problem
        if goal == "play" and is_refused_while_playing(action):
            problem = f"refused {action.button} while playing (it could pause or quit)"
            log.warning(problem)
            action = SAFE_DEFAULT
        # A move plan's further actions, only while playing, without Start or Back (S1.10.2).
        then = tuple(a for a in decision.then if not is_refused_while_playing(a))
        dropped = decision.dropped
        if len(then) < len(decision.then):
            refused = "refused start or back in the plan while playing (it could pause or quit)"
            log.warning(refused)
            dropped = f"{dropped}; {refused}" if dropped else refused
        run_log.step(
            elapsed,
            decision.screen_type,
            action,
            decision.reason,
            decision.cost_usd,
            screenshot_file,
            problem,
            note=decision.note,
            target=decision.target,
            stuck=stuck is not None,
            retried=decision.retried,
            then=then,
            dropped=dropped,
            reply=decision.reply,
        )
        if decision.problem is None:  # a failed or unusable call's "other" is no reading (B14)
            play_state.update(screen_type=decision.screen_type)
        counts = goal == "play" and decision.screen_type == "gameplay" and action.kind != "wait"
        previous_frame, previous_move = frame, (action if counts else None)

        if goal == "reach gameplay":
            gameplay_readings = gameplay_readings + 1 if decision.screen_type == "gameplay" else 0
            if gameplay_readings >= GAMEPLAY_READINGS_NEEDED:
                reached_after = clock() - started
                goal, play_started = "play", clock()
                play_state.update(playing=True)
        recent.append(Step(decision.screen_type, action, decision.reason, then))
        for index, each in enumerate((action, *then)):
            playing_s = clock() - play_started if play_started is not None else 0.0
            if index and (stop.is_set() or playing_s >= game.play_time_min * 60):
                log.info("plan cut short: %d of its %d actions done", index, 1 + len(then))
                break  # a crash, hang or the end of play time stops a plan (S1.10.2 AC3)
            if each.kind != "wait":
                play_state.update(last_input_s=clock() - started)
            controller.perform(each)

    play_state.update(playing=False)
    ended = clock()
    played_s = ended - play_started if play_started is not None else 0.0
    result = AgentResult(outcome, reached_after, played_s)
    details = {"reached_gameplay_after_s": reached_after, "played_s": played_s}
    if error:
        details["error"] = error
    details.update(result_extra or {})
    if on_end is not None:
        play_from_s = play_started - started if play_started is not None else None
        details.update(on_end(play_from_s, ended - started))
    run_log.result(
        outcome=outcome, calls=budget.game_calls, spent_usd=budget.game_spent_usd, **details
    )
    return result


def still_moves_after(
    moves: list[Action], before: Image.Image | None, move: Action | None, after: Image.Image
) -> list[Action]:
    """The run of moves that barely changed the screen, once the after screenshot is in.

    move is the action taken at the before screenshot, or None if it doesn't
    count (not playing, not gameplay, a wait). It joins the run when it
    changed under STUCK_CHANGE_BELOW of the screen; otherwise the run starts
    over. The after screenshot's type isn't known yet: so small a change from
    a gameplay screenshot counts as still gameplay.
    """
    if before is None or move is None or changed_share(before, after) >= STUCK_CHANGE_BELOW:
        return []
    return [*moves, move]


def is_refused_while_playing(action: Action) -> bool:
    """Start or Back, in a press, hold or move: they could pause or quit the game."""
    return action.kind in ("press", "hold", "move") and action.button in REFUSED_WHILE_PLAYING
