"""End-to-end tests for multi-game runs (F1.6): run.main() with several stand-in games.

main() is called in-process with the fake model, as in test_run.py; the
stand-in games, window capture, virtual pad and run folder are real. Each
game plays 6 s, so a 3-game run takes about a minute. Keep games closed
while these run. Built for S1.6.1, S1.6.2 and S1.6.3.
"""

import uuid

import pytest

from game_smoke_tester.run import EXIT_FAILED, EXIT_OK, EXIT_STOPPED, main
from tests.run_helpers import (
    FakeDecider,
    game_logs,
    run_folders,
    tagged_still_running,
    write_games_config,
)
from tests.tagged import end_tagged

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
