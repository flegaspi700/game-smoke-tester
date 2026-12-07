"""Unit tests for game_smoke_tester.agent: the step loop and the cost cap (S1.4.3, S1.4.4).

Everything around the loop is faked: FakeGame scripts the screen types the
model reports, FakeController records actions and moves a FakeClock forward
by each action's length, and FakeCapture returns a small image. So a
3-minute play time runs in milliseconds, with no window, pad or model.
"""

import dataclasses
import json

import pytest
from PIL import Image

from game_smoke_tester.agent import Budget, StopSignal, run_agent
from game_smoke_tester.capture import NoFrame
from game_smoke_tester.config import GameConfig, load_config
from game_smoke_tester.controller import Action
from game_smoke_tester.run_log import RunLog
from game_smoke_tester.vision import SAFE_DEFAULT, AgentError, Decider, Decision, ModelReply

STEP_S = 3  # each fake action takes this long on the fake clock
GAME = GameConfig(
    name="Fake game",
    app_id=None,
    command=["fake.exe"],
    process=None,
    play_time_min=1,
    menu_timeout_min=2,
)


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class FakeController:
    def __init__(self, clock, on_action=None):
        self.clock = clock
        self.actions: list[Action] = []
        self.on_action = on_action

    def perform(self, action: Action) -> None:
        self.actions.append(action)
        self.clock.now += STEP_S
        if self.on_action:
            self.on_action(len(self.actions))


class FakeCapture:
    def __init__(self, frames=None):
        self.frames = list(frames or [])

    def grab(self):
        if self.frames:
            return self.frames.pop(0)
        return Image.new("RGB", (32, 18), (10, 20, 30))


class FakeGame:
    """A Decider stand-in: reports the scripted screen types in turn, then the last one forever."""

    def __init__(self, screens, action=None, cost=0.01, actions=None):
        self.screens = list(screens)
        self.action = action or Action(kind="press", button="a")
        self.actions = list(actions or [])
        self.cost = cost
        self.goals: list[str] = []
        self.hints: list[str | None] = []
        self.stucks: list[list[Action] | None] = []

    def decide(
        self,
        screenshot,
        goal,
        recent,
        hint=None,
        stuck=None,
        may_retry=None,
        count_unavailable=None,
    ) -> Decision:
        self.goals.append(goal)
        self.hints.append(hint)
        self.stucks.append(stuck)
        screen = self.screens.pop(0) if len(self.screens) > 1 else self.screens[0]
        action = self.actions.pop(0) if self.actions else self.action
        return Decision(action, f"saw {screen}", screen, self.cost)


@pytest.fixture
def clock():
    return FakeClock()


def run(
    tmp_path,
    decider,
    clock,
    *,
    controller=None,
    budget=None,
    stop=None,
    capture=None,
    game=GAME,
    on_end=None,
):
    log_path = tmp_path / "run_log.jsonl"
    with RunLog(log_path) as log:
        log.meta(game=game.name, settings={}, versions={})
        result = run_agent(
            game,
            capture or FakeCapture(),
            controller or FakeController(clock),
            budget or Budget(cap_usd=100),
            log,
            stop or StopSignal(),
            decider,
            clock=clock,
            on_end=on_end,
        )
    lines = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    return result, lines


# --- S1.4.3 AC1: title, menu, loading, gameplay: reached gameplay, then play for the play time ---


def test_agent_reaches_gameplay_records_the_time_then_plays_for_the_play_time(tmp_path, clock):
    """S1.4.3 AC1"""
    game = FakeGame(["menu", "menu", "loading", "gameplay", "gameplay"])

    result, lines = run(tmp_path, game, clock)

    assert result.outcome == "played"
    assert result.reached_gameplay_after_s == 4 * STEP_S  # after the 5th reading
    assert 60 <= result.played_s < 60 + STEP_S
    assert game.goals[:5] == ["reach gameplay"] * 5 and set(game.goals[5:]) == {"play"}
    steps = [line for line in lines if line["type"] == "step"]
    assert len(steps) == len(game.goals)
    assert all((tmp_path / step["screenshot_file"]).exists() for step in steps)
    assert lines[-1]["type"] == "result" and lines[-1]["outcome"] == "played"
    assert lines[-1]["reached_gameplay_after_s"] == 4 * STEP_S


# --- S1.4.3 AC2: one "gameplay" reading between menus doesn't count ---


def test_a_single_gameplay_reading_is_not_gameplay(tmp_path, clock):
    """S1.4.3 AC2"""
    game = FakeGame(["menu", "gameplay", "menu", "menu", "gameplay", "gameplay"])

    result, _ = run(tmp_path, game, clock)

    assert game.goals[:6] == ["reach gameplay"] * 6
    assert result.reached_gameplay_after_s == 5 * STEP_S


# --- S1.4.3 AC3: never reaching gameplay ends at the menu timeout ---


def test_never_reaching_gameplay_stops_at_the_menu_timeout(tmp_path, clock):
    """S1.4.3 AC3"""
    game = FakeGame(["menu"])

    result, lines = run(tmp_path, game, clock)

    assert result.outcome == "didn't reach gameplay"
    assert result.reached_gameplay_after_s is None
    assert len(game.goals) == 2 * 60 // STEP_S  # 2 min menu timeout, 3 s a step
    assert lines[-1]["outcome"] == "didn't reach gameplay"


# --- S1.4.3 AC4: a crash or hang stops the loop within one step ---


@pytest.mark.parametrize("problem", ["crash", "hang"])
def test_watchdog_report_stops_the_loop_within_one_step(tmp_path, clock, problem):
    """S1.4.3 AC4"""
    stop = StopSignal()
    controller = FakeController(clock, on_action=lambda n: n == 3 and stop.set(problem))
    game = FakeGame(["gameplay"])

    result, lines = run(tmp_path, game, clock, controller=controller, stop=stop)

    assert result.outcome == f"stopped: {problem}"
    assert len(game.goals) == 3  # no model call after the report
    assert lines[-1]["outcome"] == f"stopped: {problem}"


def test_agent_error_ends_the_game_as_agent_error(tmp_path, clock):
    """S1.4.3 AC4 and S1.4.2 AC3 (3 failed calls in a row end the game)"""

    class Unreachable:
        def decide(self, screenshot, goal, recent, **context):
            raise AgentError("3 model calls failed in a row; last: 503")

    result, lines = run(tmp_path, Unreachable(), clock)

    assert result.outcome == "agent error"
    assert "503" in lines[-1]["error"]


def test_no_frame_waits_without_calling_the_model(tmp_path, clock):
    """S1.4.3 AC1 (edge: the window can't be captured for a moment)"""
    capture = FakeCapture([NoFrame("window minimised"), NoFrame("window minimised")])
    game = FakeGame(["gameplay"])
    controller = FakeController(clock)

    result, lines = run(tmp_path, game, clock, controller=controller, capture=capture)

    steps = [line for line in lines if line["type"] == "step"]
    assert (
        steps[0]["problem"] == "no frame: window minimised" and steps[0]["screenshot_file"] is None
    )
    assert controller.actions[:2] == [SAFE_DEFAULT, SAFE_DEFAULT]
    assert len(game.goals) == len(controller.actions) - 2
    assert result.outcome == "played"


# --- S1.4.3 AC5: Start and Back are refused while playing ---


@pytest.mark.parametrize("button", ["start", "back"])
def test_start_or_back_while_playing_is_refused_and_logged(tmp_path, clock, button):
    """S1.4.3 AC5"""
    pause = Action(kind="press", button=button)
    game = FakeGame(["gameplay"], actions=[Action(kind="press", button="a")] * 2 + [pause])
    controller = FakeController(clock)

    _, lines = run(tmp_path, game, clock, controller=controller)

    assert pause not in controller.actions
    assert controller.actions[2] == SAFE_DEFAULT
    refused = [line for line in lines if line["type"] == "step" and line["problem"]]
    assert len(refused) == 1 and f"refused {button} while playing" in refused[0]["problem"]


def test_start_is_allowed_while_reaching_gameplay(tmp_path, clock):
    """S1.4.3 AC5 (edge: menus often need Start)"""
    start = Action(kind="press", button="start")
    game = FakeGame(["menu", "gameplay", "gameplay"], actions=[start])
    controller = FakeController(clock)

    run(tmp_path, game, clock, controller=controller)

    assert controller.actions[0] == start


# --- S1.4.4 AC1: at the cap, no more calls; the game ends "stopped: cost cap" ---


def test_reaching_the_cap_stops_further_model_calls(tmp_path, clock):
    """S1.4.4 AC1 ($2 cap, $0.40 a call: the 5th call reaches it)"""
    game = FakeGame(["menu"], cost=0.40)
    budget = Budget(cap_usd=2.0)

    result, lines = run(tmp_path, game, clock, budget=budget)

    assert result.outcome == "stopped: cost cap"
    assert len(game.goals) == 5
    assert budget.exhausted and budget.calls == 5
    assert lines[-1]["outcome"] == "stopped: cost cap"


def test_an_already_spent_budget_makes_no_calls(tmp_path, clock):
    """S1.4.4 AC1 (edge: a run-wide budget used up by an earlier game)"""
    budget = Budget(cap_usd=2.0)
    budget.spend(2.5)
    game = FakeGame(["menu"])

    result, _ = run(tmp_path, game, clock, budget=budget)

    assert result.outcome == "stopped: cost cap"
    assert game.goals == []


def test_spending_under_the_cap_is_not_exhausted():
    """S1.4.4 AC1 (edge: just under the cap)"""
    budget = Budget(cap_usd=2.0)
    budget.spend(1.99)

    assert not budget.exhausted


# --- S1.9.2 AC1, AC3: the run's Budget counts 503s; the 4th makes the model unavailable ---


def test_the_budget_counts_503s_and_the_4th_makes_the_model_unavailable():
    """S1.9.2 AC1 (the count is the run's: Budget lives for the whole run)"""
    budget = Budget(cap_usd=2.0)

    totals = [budget.count_unavailable() for _ in range(3)]

    assert totals == [1, 2, 3] and not budget.model_unavailable
    assert budget.count_unavailable() == 4 and budget.model_unavailable


def test_a_new_budget_has_the_model_available():
    """S1.9.2 AC1 (edge: no 503s yet)"""
    assert not Budget(cap_usd=2.0).model_unavailable


def test_the_agent_counts_503s_in_the_runs_budget_and_ends_as_an_agent_error(tmp_path, clock):
    """S1.9.2 AC1 (3 503s in earlier games: this game's first 503 stops it, naming the model)"""
    budget = Budget(cap_usd=100)
    for _ in range(3):
        budget.count_unavailable()

    def unavailable(image, prompt):
        raise RuntimeError("503 UNAVAILABLE. high demand")

    result, lines = run(tmp_path, Decider(unavailable), clock, budget=budget)

    assert result.outcome == "agent error"
    assert lines[-1]["error"].startswith(
        "gemini-4-hydrogen is unavailable: 4 calls answered 503 UNAVAILABLE; last: 503"
    )
    assert budget.model_unavailable


# --- S1.4.4 AC2: no cap in the config means the $2 default ---


def test_no_cap_in_the_config_gives_a_2_dollar_budget(tmp_path):
    """S1.4.4 AC2"""
    config = tmp_path / "games.toml"
    config.write_text('[[games]]\nname = "G"\ncommand = ["g.exe"]\n', encoding="utf-8")

    budget = Budget.for_run(load_config(config))

    assert budget.cap_usd == 2.0


# --- S1.4.4 AC3: the run log has the number of calls and the total spend ---


def test_result_line_has_the_calls_and_total_spend(tmp_path, clock):
    """S1.4.4 AC3"""
    game = FakeGame(["menu", "gameplay", "gameplay"], cost=0.01)

    _, lines = run(tmp_path, game, clock)

    steps = [line for line in lines if line["type"] == "step"]
    assert lines[-1]["calls"] == len(steps)
    assert lines[-1]["spent_usd"] == pytest.approx(sum(step["cost_usd"] for step in steps))


# --- S2.2.1: on_end gets the play period, and what it returns joins the result line ---


def test_on_end_gets_the_play_period_once_and_its_fields_join_the_result_line(tmp_path, clock):
    """S2.2.1 AC1 (the frame times are judged on the play period; S2.2.2 uses it)"""
    calls = []

    def on_end(play_from_s, play_to_s):
        calls.append((play_from_s, play_to_s))
        return {"fps": {"average": 60.0, "low_1pct": 55.0, "stutters": 0}}

    game = FakeGame(["menu", "gameplay", "gameplay"])
    result, lines = run(tmp_path, game, clock, on_end=on_end)

    assert calls == [(2 * STEP_S, 2 * STEP_S + result.played_s)]
    assert lines[-1]["type"] == "result" and lines[-1]["outcome"] == "played"
    assert lines[-1]["fps"] == {"average": 60.0, "low_1pct": 55.0, "stutters": 0}


def test_on_end_without_gameplay_has_no_play_period(tmp_path, clock):
    """S2.2.1 AC1 (edge: gameplay never reached, so there's no play period)"""
    calls = []
    game = FakeGame(["menu"])

    run(tmp_path, game, clock, on_end=lambda *period: calls.append(period) or {})

    assert calls == [(None, GAME.menu_timeout_min * 60)]


# --- S1.4.6: the model's note for a step is written with that step ---


def test_a_decisions_note_is_written_in_its_step_line(tmp_path, clock):
    """S1.4.6 AC2 (notes visible in the run log for the AC3 check)"""

    class NotingGame(FakeGame):
        def decide(self, screenshot, goal, recent, **context) -> Decision:
            decision = super().decide(screenshot, goal, recent, **context)
            note = "B closes popups" if len(self.goals) == 1 else None
            return Decision(
                decision.action, decision.reason, decision.screen_type, decision.cost_usd,
                note=note,
            )  # fmt: skip

    _, lines = run(tmp_path, NotingGame(["menu"]), clock)

    steps = [line for line in lines if line["type"] == "step"]
    assert steps[0]["note"] == "B closes popups"
    assert "note" not in steps[1]


# --- S1.7.1: the game's hint is passed to the decider ---


def test_the_games_play_hint_is_passed_to_every_decision(tmp_path, clock):
    """S1.7.1 AC1 (from the game's config to the prompt)"""
    game = dataclasses.replace(GAME, play_hint="Head for white circles.")
    decider = FakeGame(["gameplay"])

    run(tmp_path, decider, clock, game=game)

    assert decider.hints and set(decider.hints) == {"Head for white circles."}


# --- S1.7.3 AC5: the target sent with a step is written in its step line ---


def test_a_steps_target_is_written_in_its_step_line(tmp_path, clock):
    """S1.7.3 AC5"""

    class TargetingGame(FakeGame):
        def decide(self, screenshot, goal, recent, **context) -> Decision:
            decision = super().decide(screenshot, goal, recent, **context)
            target = "the door" if len(self.goals) == 3 else None
            return dataclasses.replace(decision, target=target)

    _, lines = run(tmp_path, TargetingGame(["gameplay"]), clock)

    steps = [line for line in lines if line["type"] == "step"]
    assert steps[2]["target"] == "the door"
    assert "target" not in steps[1] and "target" not in steps[3]


# --- S1.7.4: noticing when stuck ---

RIGHT = Action(kind="stick", stick="left", direction="right", duration_s=1)
STILL = Image.new("RGB", (128, 80), (70, 90, 60))


class SameScreenModel:
    """A fake model behind the real Decider: always gameplay, always pushing right."""

    def __init__(self):
        self.prompts: list[str] = []

    def __call__(self, image: bytes, prompt: str) -> ModelReply:
        self.prompts.append(prompt)
        payload = {
            "screen_type": "gameplay",
            "reason": "push right",
            "action": {"kind": "stick", "stick": "left", "direction": "right", "duration_s": 1},
        }
        return ModelReply(json.dumps(payload), 1000, 50)


def stuck_steps(lines) -> list[int]:
    return [n for n, line in enumerate(steps_of(lines), start=1) if line.get("stuck")]


def steps_of(lines) -> list[dict]:
    return [line for line in lines if line["type"] == "step"]


def test_three_moves_that_barely_change_the_screen_make_the_next_prompt_say_stuck(tmp_path, clock):
    """S1.7.4 AC1 [integration] (agent loop, real Decider and run log, a picture that never
    changes); S1.7.4 AC5 (the step line says "stuck": true)"""
    model = SameScreenModel()

    _, lines = run(tmp_path, Decider(model), clock, capture=FakeCapture([STILL] * 30))

    # Steps 1-2 reach gameplay; play steps 3, 4 and 5 push right into a still picture,
    # so step 6 (the 4th play step) is the first sent with the notice, and it repeats.
    assert all("seem stuck" not in prompt for prompt in model.prompts[:5])
    assert "left stick right; left stick right; left stick right" in model.prompts[5]
    assert stuck_steps(lines)[:3] == [6, 7, 8]


def alternating_frames(count: int) -> list[Image.Image]:
    dark, light = Image.new("RGB", (128, 80), (20, 20, 20)), Image.new("RGB", (128, 80), (230,) * 3)
    return [dark if n % 2 else light for n in range(count)]


def test_moves_that_change_the_screen_are_never_stuck(tmp_path, clock):
    """S1.7.4 AC2"""
    game = FakeGame(["gameplay"], action=RIGHT)

    _, lines = run(tmp_path, game, clock, capture=FakeCapture(alternating_frames(40)))

    assert len(game.stucks) > 10 and set(map(bool, game.stucks)) == {False}
    assert stuck_steps(lines) == []


def test_the_stuck_check_does_not_apply_while_reaching_gameplay(tmp_path, clock):
    """S1.7.4 AC3 (menus and loading: pressing A at a still screen for the whole menu timeout)"""
    game = FakeGame(["menu"])

    run(tmp_path, game, clock, capture=FakeCapture([STILL] * 60))

    assert len(game.stucks) > 10 and set(map(bool, game.stucks)) == {False}


def test_waiting_at_a_still_screen_is_not_stuck(tmp_path, clock):
    """S1.7.4 AC1 (any action but a wait)"""
    game = FakeGame(["gameplay"], action=Action(kind="wait", duration_s=1))

    run(tmp_path, game, clock, capture=FakeCapture([STILL] * 40))

    assert set(map(bool, game.stucks)) == {False}


def test_the_stuck_notice_lists_the_last_3_moves_and_a_missing_frame_starts_over(tmp_path, clock):
    """S1.7.4 AC1 (the 3 actions listed, newest last; edge: no frame breaks the run)"""
    presses = [Action(kind="press", button=b) for b in "aabxyab"]
    frames = [STILL] * 6 + [NoFrame("minimised")] + [STILL] * 20
    game = FakeGame(["gameplay"], actions=presses, action=RIGHT)

    run(tmp_path, game, clock, capture=FakeCapture(frames))

    # Calls 1-2 reach gameplay (a, a). In play: b, x, y into a still picture, so call 6
    # is stuck on them. Then no frame: the run starts over with a (call 6's), b, right...
    buttons = lambda stuck: [a.button or a.direction for a in stuck] if stuck else None  # noqa: E731
    assert [buttons(s) for s in game.stucks[:10]] == [
        None, None, None, None, None,
        ["b", "x", "y"],
        None, None, None,
        ["b", "right", "right"],
    ]  # fmt: skip


# --- B14: a failed model call doesn't change what the agent thinks is on screen ---


class WatchedGame:
    """Scripted decisions; at each step it notes the PlayState the picture watch would read."""

    def __init__(self, play_state, decisions):
        self.play_state = play_state
        self.decisions = list(decisions)
        self.seen: list[str] = []

    def decide(
        self,
        screenshot,
        goal,
        recent,
        hint=None,
        stuck=None,
        may_retry=None,
        count_unavailable=None,
    ) -> Decision:
        self.seen.append(self.play_state.read().screen_type)
        return self.decisions.pop(0) if len(self.decisions) > 1 else self.decisions[0]


def test_a_failed_model_call_keeps_the_last_screen_type_for_the_picture_watch(tmp_path, clock):
    """B14 (Vampire Survivors' Game Over screen, a still menu, was called a freeze after a
    timed-out call recorded the screen as "other")"""
    from game_smoke_tester.agent import PlayState

    play_state = PlayState()
    failed = Decision(SAFE_DEFAULT, "", "other", 0.0, "model call failed: 504 DEADLINE_EXCEEDED")
    unusable = Decision(SAFE_DEFAULT, "", "other", 0.01, "unusable reply: no action")
    press = Action(kind="press", button="a")
    game = WatchedGame(
        play_state,
        [
            Decision(press, "x", "gameplay", 0.01),
            Decision(press, "x", "gameplay", 0.01),
            Decision(press, "Game Over: press A", "menu", 0.01),
            failed,
            unusable,
            Decision(press, "x", "gameplay", 0.01),
        ],
    )
    log_path = tmp_path / "run_log.jsonl"
    with RunLog(log_path) as log:
        log.meta(game=GAME.name, settings={}, versions={})
        run_agent(
            GAME, FakeCapture(), FakeController(clock), Budget(cap_usd=100), log,
            StopSignal(), game, clock=clock, play_state=play_state,
        )  # fmt: skip

    # What the watch read before each step: still "menu" after the failed and unusable calls.
    assert game.seen[:7] == ["", "gameplay", "gameplay", "menu", "menu", "menu", "gameplay"]


# --- S1.10.2 AC1, AC3, AC4: the agent performs a plan, stops it when told, refuses Start/Back ---


class PlanGame:
    """A Decider stand-in: gameplay twice to start playing, then the scripted plans in turn."""

    def __init__(self, plans):
        self.plans = list(plans)
        self.calls = 0

    def decide(
        self,
        screenshot,
        goal,
        recent,
        hint=None,
        stuck=None,
        may_retry=None,
        count_unavailable=None,
    ) -> Decision:
        self.calls += 1
        if goal != "play":
            return Decision(Action(kind="wait", duration_s=1), "start", "gameplay", 0.01)
        action, then = self.plans.pop(0) if len(self.plans) > 1 else self.plans[0]
        return Decision(action, "plan", "gameplay", 0.01, then=tuple(then))


JUMP = Action(kind="move", stick="left", direction="right", duration_s=0.8, button="a")
HIT = Action(kind="press", button="x")
STEER_LEFT = Action(kind="stick", stick="left", direction="left", duration_s=0.5)


def test_a_plans_actions_are_performed_in_order_after_its_action(tmp_path, clock):
    """S1.10.2 AC1 (performed in order, no model call between them)"""
    controller = FakeController(clock)
    game = PlanGame([(JUMP, [HIT, STEER_LEFT])])

    run(tmp_path, game, clock, controller=controller)

    played = controller.actions[2:]  # after the two steps that start playing
    assert played[:3] == [JUMP, HIT, STEER_LEFT]
    # 3 actions per model call, no call between them; only the last plan may be cut short by
    # the end of play time (AC3).
    plans = game.calls - 2
    assert 2 + 3 * (plans - 1) < len(controller.actions) <= 2 + 3 * plans


def test_a_stop_during_a_plan_drops_the_rest_of_it(tmp_path, clock):
    """S1.10.2 AC3 (a crash or hang during the plan)"""
    stop = StopSignal()
    controller = FakeController(clock, on_action=lambda n: n == 3 and stop.set("crash"))

    result, _ = run(
        tmp_path, PlanGame([(JUMP, [HIT, STEER_LEFT])]), clock, controller=controller, stop=stop
    )

    assert len(controller.actions) == 3 and controller.actions[2] == JUMP  # the rest dropped
    assert result.outcome == "stopped: crash"


def test_the_play_time_ending_during_a_plan_drops_the_rest_of_it(tmp_path, clock):
    """S1.10.2 AC3 (the play time is checked between the plan's actions too)"""
    controller = FakeController(clock)

    run(tmp_path, PlanGame([(JUMP, [STEER_LEFT, HIT])]), clock, controller=controller)

    play_started = 1000.0 + STEP_S  # FakeClock starts at 1000; play starts after one action
    # Each plan takes 3 actions (9 s): without a check between them, play would run up to a
    # whole plan past its time; with it, at most the one action under way.
    assert clock.now - play_started <= GAME.play_time_min * 60 + STEP_S


@pytest.mark.parametrize("button", ["start", "back"])
def test_start_or_back_in_a_plan_is_refused_while_playing(tmp_path, clock, button):
    """S1.10.2 AC4 (as for single actions)"""
    controller = FakeController(clock)
    pause = Action(kind="press", button=button)
    pause_move = Action(kind="move", stick="left", direction="up", duration_s=1, button=button)

    run(tmp_path, PlanGame([(pause_move, [pause, HIT])]), clock, controller=controller)

    assert all(action.button not in ("start", "back") for action in controller.actions)
    assert HIT in controller.actions


def test_the_agent_logs_a_plan_in_its_step_line(tmp_path, clock):
    """S1.10.3 AC1 (the agent passes the plan to the run log)"""
    _, lines = run(tmp_path, PlanGame([(JUMP, [HIT, STEER_LEFT])]), clock)

    step = [line for line in lines if line["type"] == "step"][2]  # the first play step
    assert step["action"]["kind"] == "move"
    assert step["then"] == [
        {"kind": "press", "button": "x"},
        {"kind": "stick", "stick": "left", "direction": "left", "duration_s": 0.5},
    ]


# --- S5.3.2 AC1: a call line before each model call, and each step's reply ---


def test_each_model_call_is_logged_as_it_starts_and_its_reply_with_the_step(tmp_path, clock):
    """S5.3.2 AC1"""
    text = json.dumps(
        {"screen_type": "menu", "reason": "Title", "action": {"kind": "press", "button": "a"}}
    )
    decider = Decider(call_model=lambda image, prompt: ModelReply(text, 2000, 100))
    game = dataclasses.replace(GAME, menu_timeout_min=0.2)  # 12 s of menus: a few steps

    _, lines = run(tmp_path, decider, clock, game=game)

    steps = [n for n, line in enumerate(lines) if line["type"] == "step"]
    assert len(steps) >= 3
    for n in steps:
        assert lines[n - 1] == {"type": "call", "at_s": lines[n]["at_s"]}
        assert lines[n]["reply"] == text
    assert sum(line["type"] == "call" for line in lines) == len(steps)
