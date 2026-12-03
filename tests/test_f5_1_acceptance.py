"""F5.1 acceptance test: the panel command serves a page on 127.0.0.1 only, listing
the games in games.toml with each one's last result, and linking past reports.

Starts `python -m game_smoke_tester.panel` as a process, with a temporary
games.toml and runs folder, and reads it with urllib. Built for F5.1.
"""

import psutil
import pytest

from tests.panel_helpers import get, get_json, running_panel, write_games, write_run


@pytest.mark.xfail(strict=True, reason="F5.1 is being built")
def test_the_panel_lists_each_games_last_result_and_links_past_reports(tmp_path):
    """F5.1 Done when"""
    config = write_games(tmp_path, ["Game A", "Game B"])
    runs = tmp_path / "runs"
    write_run(runs, "20261130-145601", [{"name": "Game A", "spent_usd": 0.123}])
    write_run(
        runs, "20261201-100000", [{"name": "Game A", "spent_usd": 0.2, "issues": ["stutter"]}]
    )

    with running_panel(config, runs) as (base, process):
        status, _, page = get(base + "/")
        games = get_json(base + "/api/games")["games"]
        past = get_json(base + "/api/runs")["runs"]
        report_status, _, report = get(base + past[0]["report"])
        listening = [
            c.laddr.ip
            for c in psutil.Process(process.pid).net_connections(kind="inet")
            if c.status == psutil.CONN_LISTEN
        ]

    assert status == 200 and "Games" in page
    assert [game["name"] for game in games] == ["Game A", "Game B"]
    last = games[0]["last"]
    assert (last["verdict"], last["date"], last["cost_usd"]) == ("Warning", "2026-12-01 10:00", 0.2)
    assert last["report"] == "/runs/20261201-100000/report.html#game-1"
    assert games[1]["last"] is None
    assert [run["folder"] for run in past] == ["20261201-100000", "20261130-145601"]
    assert report_status == 200 and "Report 20261201-100000" in report
    assert listening and set(listening) == {"127.0.0.1"}
