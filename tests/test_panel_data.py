"""Tests for panel_data.py: the games with each one's last result, and the past runs, as
the control panel shows them. Run folders are written by tests/panel_helpers.py.
Built for S5.1.2.
"""

from game_smoke_tester import panel_data
from tests.panel_helpers import write_games, write_run


def test_no_games_toml_says_to_copy_the_example(tmp_path):
    """S5.1.2 AC2"""
    answer = panel_data.games_answer(tmp_path / "games.toml", tmp_path / "runs")
    assert answer["games"] == []
    assert answer["error"] == (
        f"No games config at {tmp_path / 'games.toml'}: "
        "copy games.example.toml to games.toml and list your games in it"
    )


def test_a_bad_games_toml_says_what_is_wrong(tmp_path):
    """S5.1.2 AC2 (edge): a config that can't be read gives load_config's own message."""
    config = tmp_path / "games.toml"
    config.write_text("[[games]]\nname = 3\n", encoding="utf-8")
    answer = panel_data.games_answer(config, tmp_path / "runs")
    assert answer["games"] == []
    assert answer["error"].startswith("Bad games config: ")
    assert "name" in answer["error"]


def test_each_game_gets_its_newest_finished_result(tmp_path):
    """S5.1.2 AC1: the newest run with a result line for the game, its date, cost and
    report link (to the game's section); a run still going is passed over."""
    config = write_games(tmp_path, ["Game A", "Game B", "Game C"], cost_cap_usd=2.5)
    runs = tmp_path / "runs"
    write_run(runs, "20261129-090000", [{"name": "Game A", "issues": ["crash"]}])
    write_run(
        runs,
        "20261130-145601",
        [{"name": "Game B", "spent_usd": 0.05}, {"name": "Game A", "spent_usd": 0.123}],
    )
    write_run(runs, "20261201-100000", [{"name": "Game A", "result": False}], report=False)

    answer = panel_data.games_answer(config, runs)

    assert answer["cost_cap_usd"] == 2.5
    assert "error" not in answer
    a, b, c = answer["games"]
    assert a["name"] == "Game A"
    assert a["last"] == {
        "verdict": "Pass",
        "reason": "played the full time with no issues",
        "date": "2026-11-30 14:56",
        "cost_usd": 0.123,
        "report": "/runs/20261130-145601/report.html#game-2",
    }
    assert b["last"]["cost_usd"] == 0.05
    assert c == {"name": "Game C", "last": None}


def test_a_result_without_a_report_has_no_report_link(tmp_path):
    """S5.1.2 AC1 (edge): a run cut short before its report was built."""
    config = write_games(tmp_path, ["Game A"])
    write_run(tmp_path / "runs", "20261130-145601", [{"name": "Game A"}], report=False)
    last = panel_data.games_answer(config, tmp_path / "runs")["games"][0]["last"]
    assert last["report"] is None


def test_no_runs_folder_means_no_results_and_no_runs(tmp_path):
    """S5.1.2 AC1 (edge): before the first run."""
    config = write_games(tmp_path, ["Game A"])
    assert panel_data.games_answer(config, tmp_path / "runs")["games"][0]["last"] is None
    assert panel_data.list_runs(tmp_path / "runs") == []


def test_past_runs_are_listed_newest_first_with_their_games_cost_and_report(tmp_path):
    """S5.1.2 AC1: each past run links its report; folders that aren't runs are left out."""
    runs = tmp_path / "runs"
    write_run(runs, "20261130-145601", [{"name": "Game A", "spent_usd": 0.1}])
    write_run(
        runs,
        "20261130-145601-2",
        [{"name": "Game A", "spent_usd": 0.2, "issues": ["stutter"]}, {"name": "Game B"}],
    )
    write_run(runs, "20261201-100000", [{"name": "Game A", "result": False}], report=False)
    (runs / "s181").mkdir()  # a spike's folder
    (runs / "sample-report").mkdir()

    listed = panel_data.list_runs(runs)

    assert [run["folder"] for run in listed] == [
        "20261201-100000",
        "20261130-145601-2",
        "20261130-145601",
    ]
    newest, second, _ = listed
    assert newest["report"] is None
    assert newest["games"] == [{"name": "Game A", "verdict": "Inconclusive"}]
    assert second == {
        "folder": "20261130-145601-2",
        "started": "2026-11-30 14:56",
        "games": [
            {"name": "Game A", "verdict": "Warning"},
            {"name": "Game B", "verdict": "Pass"},
        ],
        "cost_usd": 0.3,
        "report": "/runs/20261130-145601-2/report.html",
    }


def test_a_run_folder_with_no_games_is_listed_empty(tmp_path):
    """S5.1.2 AC1 (edge): a run that stopped before its first game."""
    (tmp_path / "runs" / "20261130-145601").mkdir(parents=True)
    listed = panel_data.list_runs(tmp_path / "runs")
    assert listed == [
        {
            "folder": "20261130-145601",
            "started": "2026-11-30 14:56",
            "games": [],
            "cost_usd": 0.0,
            "report": None,
        }
    ]
