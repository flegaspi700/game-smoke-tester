"""End-to-end tests for multi-game runs (F1.6): run.main() with several stand-in games.

main() is called in-process with the fake model, as in test_run.py; the
stand-in games, window capture, virtual pad and run folder are real. Each
game plays 6 s, so a 3-game run takes about a minute. Keep games closed
while these run. Built for S1.6.1, S1.6.2 and S1.6.3.
"""

import json
import uuid

import pytest

from game_smoke_tester.run import EXIT_FAILED, EXIT_OK, EXIT_STOPPED, main
from game_smoke_tester.vision import Decider, ModelReply
from tests.run_helpers import (
    FakeDecider,
    game_logs,
    pads_back_to,
    run_folders,
    tagged_still_running,
    write_games_config,
)
from tests.tagged import end_tagged
from tests.xinput import connected_slots

KEY = "AIza-test-key-not-real-246"


@pytest.fixture
def tag():
    value = uuid.uuid4().hex
    yield value
    end_tagged(value)


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", KEY)


def results(run_folder) -> list[dict]:
    return [lines[-1] for lines in game_logs(run_folder)]


# --- S1.6.1 AC1: three games, the second crashes: all three run, each with its own result ---


def test_three_games_all_run_and_each_has_its_own_result(tmp_path, tag, key):
    """S1.6.1 AC1 (the second game exits by itself mid-session)"""
    games = [("Game one", []), ("Game two", ["--exit-after", "8"]), ("Game three", [])]
    runs = tmp_path / "runs"

    code = main([str(write_games_config(tmp_path, tag, games))], FakeDecider, runs)

    assert code == EXIT_OK
    [run_folder] = run_folders(runs)
    logs = game_logs(run_folder)
    assert [lines[0]["game"] for lines in logs] == ["Game one", "Game two", "Game three"]
    assert [r["outcome"] for r in results(run_folder)] == ["played", "stopped: crash", "played"]
    report = (run_folder / "report.html").read_text(encoding="utf-8")
    assert all(name in report for name in ("Game one", "Game two", "Game three"))
    assert tagged_still_running(tag) == []


def test_each_games_result_counts_only_its_own_model_calls(tmp_path, tag, key):
    """S1.6.1 AC1 (each game's own result: its calls and spend, not the run's running total)"""
    games = [("Game one", []), ("Game two", [])]
    runs = tmp_path / "runs"

    main([str(write_games_config(tmp_path, tag, games))], FakeDecider, runs)

    [run_folder] = run_folders(runs)
    for lines in game_logs(run_folder):
        steps = [line for line in lines if line["type"] == "step"]
        result = lines[-1]
        assert result["calls"] == len(steps), (lines[0]["game"], result["calls"], len(steps))
        assert result["spent_usd"] == pytest.approx(0.001 * len(steps))


# --- S1.6.1 AC2: a game that fails to launch is recorded, and the run moves on ---


def test_a_game_that_does_not_launch_is_recorded_and_the_run_moves_on(tmp_path, tag, key):
    """S1.6.1 AC2"""
    games = [("Game one", []), ("Missing game", ["missing"]), ("Game three", [])]
    runs = tmp_path / "runs"

    code = main([str(write_games_config(tmp_path, tag, games))], FakeDecider, runs)

    assert code == EXIT_OK
    [run_folder] = run_folders(runs)
    outcomes = [r["outcome"] for r in results(run_folder)]
    assert outcomes[0] == "played" and outcomes[2] == "played"
    assert outcomes[1].startswith("didn't launch:")


def test_a_tester_error_in_one_game_does_not_stop_the_next_but_fails_the_run(tmp_path, tag, key):
    """S1.6.1 AC1 (edge: a tester error in game 1; the run goes on, and exits 1)"""
    games = [("Game one", []), ("Game two", [])]
    runs = tmp_path / "runs"
    made = []

    def decider():
        made.append(1)
        if len(made) == 1:
            return FakeDecider(raise_at_step=(2, RuntimeError("the agent broke")))
        return FakeDecider()

    code = main([str(write_games_config(tmp_path, tag, games))], decider, runs)

    assert code == EXIT_FAILED
    [run_folder] = run_folders(runs)
    assert [r["outcome"] for r in results(run_folder)] == ["tester error", "played"]


def test_ctrl_c_stops_the_whole_run_and_starts_no_more_games(tmp_path, tag, key):
    """S1.6.1 AC1 (edge: Ctrl+C in game 2 of 3 ends the run there)"""
    games = [("Game one", []), ("Game two", []), ("Game three", [])]
    runs = tmp_path / "runs"
    made = []

    def decider():
        made.append(1)
        if len(made) == 2:
            return FakeDecider(raise_at_step=(2, KeyboardInterrupt()))
        return FakeDecider()

    code = main([str(write_games_config(tmp_path, tag, games))], decider, runs)

    assert code == EXIT_STOPPED
    [run_folder] = run_folders(runs)
    assert [r["outcome"] for r in results(run_folder)] == ["played", "stopped by user"]
    assert tagged_still_running(tag) == []


# --- S1.6.2 AC1: a process the previous game left running is ended first, and noted ---


def test_a_process_left_by_the_previous_game_is_ended_and_noted(tmp_path, tag, key, monkeypatch):
    """S1.6.2 AC1 (game 1's close does nothing, as if it failed: its game is left running)"""
    import psutil

    from game_smoke_tester import run as run_module
    from game_smoke_tester.launcher import CloseResult

    real_close = run_module.close
    left: list = []

    def close(launched, *args, **kwargs):
        if not left:  # game 1: leave it running
            left.append(launched)
            return CloseResult(forced=False, already_exited=False)
        return real_close(launched, *args, **kwargs)

    monkeypatch.setattr(run_module, "close", close)
    runs = tmp_path / "runs"
    games = [("Game one", []), ("Game two", [])]

    code = main([str(write_games_config(tmp_path, tag, games))], FakeDecider, runs)

    assert code == EXIT_OK
    [run_folder] = run_folders(runs)
    second = game_logs(run_folder)[1]
    notes = [line for line in second if line["type"] == "note"]
    assert len(notes) == 1 and "Game one" in notes[0]["text"], notes
    assert str(left[0].pid) in notes[0]["text"]
    assert not psutil.pid_exists(left[0].pid)
    assert [r["outcome"] for r in results(run_folder)] == ["played", "played"]


def test_no_note_when_the_previous_game_left_nothing(tmp_path, tag, key):
    """S1.6.2 AC1 (edge: the normal case: nothing left, nothing noted)"""
    runs = tmp_path / "runs"
    games = [("Game one", []), ("Game two", [])]

    main([str(write_games_config(tmp_path, tag, games))], FakeDecider, runs)

    [run_folder] = run_folders(runs)
    assert not any(line["type"] == "note" for lines in game_logs(run_folder) for line in lines)


# --- S1.6.2 AC2: whatever happened before, the next game starts with no inputs held ---


def test_the_next_game_starts_with_no_controller_inputs_held(tmp_path, tag, key, monkeypatch):
    """S1.6.2 AC2 (an input pressed after game 1 ended is released before game 2 launches)

    Checks the pad's own report, what the tester last sent the driver: on
    this PC the Xbox app's synthetic gamepads can fill all 4 XInput slots
    during a long test run, so reading the pad back through XInput isn't
    reliable here (B9).
    """
    from game_smoke_tester import run as run_module

    real_run_game, real_launch = run_module.run_game, run_module.launch
    seen: dict = {}

    def held(controller) -> tuple:
        report = controller._pad.report
        return (
            report.wButtons, report.bLeftTrigger, report.bRightTrigger,
            report.sThumbLX, report.sThumbLY, report.sThumbRX, report.sThumbRY,
        )  # fmt: skip

    def run_game(number, game, run_folder, controller, *args, **kwargs):
        result = real_run_game(number, game, run_folder, controller, *args, **kwargs)
        if number == 1:  # after game 1, leave A held
            controller._set_button("a", pressed=True)
            controller._pad.update()
            seen["controller"] = controller
            seen["after game 1"] = held(controller)
        return result

    def launch(game, *args, **kwargs):
        if "controller" in seen:
            seen["state at game 2"] = held(seen["controller"])
        return real_launch(game, *args, **kwargs)

    monkeypatch.setattr(run_module, "run_game", run_game)
    monkeypatch.setattr(run_module, "launch", launch)
    games = [("Game one", []), ("Game two", [])]

    main([str(write_games_config(tmp_path, tag, games))], FakeDecider, tmp_path / "runs")

    assert seen["after game 1"][0] != 0  # A really was held after game 1
    assert seen["state at game 2"] == (0, 0, 0, 0, 0, 0, 0), seen["state at game 2"]


# --- S1.6.3 AC1: the cap is reached in game 2 of 4: game 2 stops, 3 and 4 are skipped ---


class FakePad:
    """Stands in for the Controller: nothing to plug in."""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None

    def release_all(self):
        pass


def test_reaching_the_cap_in_game_2_of_4_skips_games_3_and_4_without_launching(
    tmp_path, monkeypatch
):
    """S1.6.3 AC1 (unit: the run loop with a fake game runner that spends)"""
    from game_smoke_tester import run as run_module
    from game_smoke_tester.config import load_config

    config = load_config(
        write_games_config(tmp_path, "t", [(f"Game {n}", []) for n in (1, 2, 3, 4)], 1.0)
    )
    ran = []

    def run_game(number, game, run_folder, controller, budget, make_decider, previous=None):
        ran.append(game.name)
        budget.start_game()
        budget.spend(0.4 if number == 1 else 0.7)  # game 2 takes the run past $1
        return ("played" if number == 1 else "stopped: cost cap"), None

    monkeypatch.setattr(run_module, "Controller", FakePad)
    monkeypatch.setattr(run_module, "run_game", run_game)
    run_folder = tmp_path / "run"
    run_folder.mkdir()

    code = run_module.run(config, run_folder, FakeDecider)

    assert code == EXIT_OK
    assert ran == ["Game 1", "Game 2"]  # games 3 and 4 never started
    skipped = game_logs(run_folder)
    assert [lines[0]["game"] for lines in skipped] == ["Game 3", "Game 4"]
    for lines in skipped:
        assert [line["type"] for line in lines] == ["meta", "result"]
        assert lines[-1]["outcome"] == "skipped: cost cap"
        assert lines[-1]["calls"] == 0 and lines[-1]["spent_usd"] == 0


def test_a_tiny_cap_stops_game_2_and_skips_game_3_in_a_real_run(tmp_path, tag, key):
    """S1.6.3 AC1 (end to end: the fake model costs $0.001 a step; the cap is $0.02)"""
    games = [("Game one", []), ("Game two", []), ("Game three", [])]
    runs = tmp_path / "runs"

    code = main([str(write_games_config(tmp_path, tag, games, 0.02))], FakeDecider, runs)

    assert code == EXIT_OK
    [run_folder] = run_folders(runs)
    outcomes = [r["outcome"] for r in results(run_folder)]
    assert outcomes == ["played", "stopped: cost cap", "skipped: cost cap"], outcomes
    assert sum(r["spent_usd"] for r in results(run_folder)) <= 0.02 + 0.001  # one call past at most
    assert tagged_still_running(tag) == []


# --- S1.9.2 AC3: the 4th 503 in game 2 of 4: game 2 is an agent error, 3 and 4 are skipped ---


def test_the_4th_503_in_game_2_of_4_skips_games_3_and_4_without_launching(tmp_path, monkeypatch):
    """S1.9.2 AC3 (unit: the run loop with a fake game runner that meets 503s)"""
    from game_smoke_tester import run as run_module
    from game_smoke_tester.config import load_config

    config = load_config(
        write_games_config(tmp_path, "t", [(f"Game {n}", []) for n in (1, 2, 3, 4)])
    )
    ran = []

    def run_game(number, game, run_folder, controller, budget, make_decider, previous=None):
        ran.append(game.name)
        budget.start_game()
        for _ in range(2):  # 2 503s in each game: the 4th is in game 2
            budget.count_unavailable()
        return ("played" if number == 1 else "agent error"), None

    monkeypatch.setattr(run_module, "Controller", FakePad)
    monkeypatch.setattr(run_module, "run_game", run_game)
    run_folder = tmp_path / "run"
    run_folder.mkdir()

    code = run_module.run(config, run_folder, FakeDecider)

    assert code == EXIT_OK
    assert ran == ["Game 1", "Game 2"]  # games 3 and 4 never started
    skipped = game_logs(run_folder)
    assert [lines[0]["game"] for lines in skipped] == ["Game 3", "Game 4"]
    for lines in skipped:
        assert [line["type"] for line in lines] == ["meta", "result"]
        assert lines[-1]["outcome"] == "skipped: model unavailable"
        assert lines[-1]["calls"] == 0 and lines[-1]["spent_usd"] == 0


# --- S1.9.2 AC4: stopped this way, the game is closed, the pad unplugged, the report built ---


class OverloadedModel:
    """A model that answers 503 every other call (never 3 in a row), else a gameplay wait."""

    def __init__(self):
        self.calls = 0

    def __call__(self, image: bytes, prompt: str) -> ModelReply:
        self.calls += 1
        if self.calls % 2:
            raise RuntimeError("503 UNAVAILABLE. This model is currently experiencing high demand")
        payload = {
            "screen_type": "gameplay",
            "reason": "fake: playing",
            "action": {"kind": "wait", "duration_s": 0.5},
        }
        return ModelReply(json.dumps(payload), 1000, 50)


def test_a_run_stopped_by_503s_closes_the_game_unplugs_the_pad_and_builds_the_report(
    tmp_path, tag, key
):
    """S1.9.2 AC4 (end to end: the real Decider and agent with a model that answers 503 every
    other call; the 4th 503, in game one, stops the run before game two)"""
    games = [("Game one", []), ("Game two", [])]
    runs, before = tmp_path / "runs", connected_slots()

    code = main(
        [str(write_games_config(tmp_path, tag, games))],
        lambda: Decider(call_model=OverloadedModel()),
        runs,
    )

    assert code == EXIT_OK
    [run_folder] = run_folders(runs)
    first, second = results(run_folder)
    assert first["outcome"] == "agent error"
    assert first["error"].startswith("gemini-4-hydrogen is unavailable: 4 calls answered 503")
    assert second["outcome"] == "skipped: model unavailable"
    report = (run_folder / "report.html").read_text(encoding="utf-8")
    assert "gemini-4-hydrogen is unavailable" in report and "skipped: model unavailable" in report
    assert tagged_still_running(tag) == []
    assert pads_back_to(before)
