"""Tests for the control panel's server (panel.py): where it listens, a port in use, a page
with nothing from the internet, and the routes that read games and runs.

Each test starts `python -m game_smoke_tester.panel` as a process on a free port
(tests/panel_helpers.py). Built for S5.1.1 and S5.1.2.
"""

import json
import os
import re
import socket
import subprocess
import sys
import time

from tests.panel_helpers import (
    get,
    get_json,
    listening_addresses,
    post,
    running_panel,
    wait_for_state,
    write_games,
    write_run,
)


def test_the_panel_listens_on_127_0_0_1_only(tmp_path):
    """S5.1.1 AC1"""
    with running_panel(write_games(tmp_path, ["Game A"]), tmp_path / "runs") as (_, process):
        listening = listening_addresses(process.pid)
    assert listening == {"127.0.0.1"}


def test_a_port_in_use_is_reported_with_how_to_pick_another(tmp_path):
    """S5.1.1 AC2"""
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        result = subprocess.run(
            [sys.executable, "-m", "game_smoke_tester.panel", "--port", str(port),
             "--config", str(write_games(tmp_path, ["Game A"])), "--runs-dir", str(tmp_path)],
            capture_output=True, text=True, encoding="utf-8", timeout=30,
        )  # fmt: skip
    output = result.stdout + result.stderr
    assert result.returncode == 1
    assert f"Port {port} is already in use" in output
    assert "--port" in output
    assert "Traceback" not in output


def test_the_page_loads_nothing_from_the_internet(tmp_path):
    """S5.1.1 AC3: no outside address in the page, and the browser is told to load
    only from the panel itself."""
    with running_panel(write_games(tmp_path, ["Game A"]), tmp_path / "runs") as (base, _):
        status, headers, page = get(base + "/")
    assert status == 200
    assert not re.search(r"""(src|href|action)\s*=\s*["']?(https?:)?//""", page, re.I)
    assert not re.search(r"""(fetch|import)\s*\(\s*["'`](https?:)?//""", page, re.I)
    policy = headers.get("content-security-policy", "")
    assert "default-src 'self'" in policy
    assert "http" not in policy


def test_an_unknown_address_is_not_found(tmp_path):
    """S5.1.1: anything but the page and its routes is a 404."""
    with running_panel(write_games(tmp_path, ["Game A"]), tmp_path / "runs") as (base, _):
        status, _, _ = get(base + "/nothing-here")
    assert status == 404


def test_the_routes_give_each_games_last_result_and_each_runs_report(tmp_path):
    """S5.1.2 AC1: through the real server, as the page reads them."""
    config = write_games(tmp_path, ["Game A", "Game B"])
    runs = tmp_path / "runs"
    write_run(runs, "20261130-145601", [{"name": "Game A", "spent_usd": 0.123}])
    with running_panel(config, runs) as (base, _):
        games = get_json(base + "/api/games")
        past = get_json(base + "/api/runs")["runs"]
        _, _, page = get(base + "/")
        report_status, _, _ = get(base + past[0]["report"])
    assert games["cost_cap_usd"] == 3.0
    assert games["games"][0]["last"]["report"] == "/runs/20261130-145601/report.html#game-1"
    assert games["games"][1]["last"] is None
    assert past[0]["report"] == "/runs/20261130-145601/report.html"
    assert report_status == 200
    assert "/api/games" in page and "/api/runs" in page  # the page reads both


def test_a_missing_config_is_shown_on_the_page_not_an_error_page(tmp_path):
    """S5.1.2 AC2 through the server: the route still answers, with the message."""
    with running_panel(tmp_path / "games.toml", tmp_path / "runs") as (base, _):
        answer = get_json(base + "/api/games")
    assert "copy games.example.toml" in answer["error"]


def test_fifty_past_runs_are_listed_in_under_a_second(tmp_path):
    """S5.1.2 AC3: 50 runs of 5 games each, both routes the page loads."""
    names = [f"Game {n}" for n in range(1, 6)]
    config = write_games(tmp_path, names)
    runs = tmp_path / "runs"
    for day in range(1, 51):
        games = [{"name": name, "issues": ["stutter"] * 20} for name in names]
        write_run(runs, f"202611{day % 30 + 1:02}-{day:02}0000", games)
    with running_panel(config, runs) as (base, _):
        get_json(base + "/api/runs")  # the first request warms the server up
        started = time.perf_counter()
        listed = get_json(base + "/api/runs")["runs"]
        get_json(base + "/api/games")
        elapsed_s = time.perf_counter() - started
    assert len(listed) == 50
    assert elapsed_s < 1.0, f"took {elapsed_s:.2f} s"


def test_a_file_outside_the_runs_folder_is_not_served(tmp_path):
    """S5.1.2: /runs serves the run folders only, never a path that leads out of them."""
    (tmp_path / "secret.txt").write_text("not for the page", encoding="utf-8")
    runs = tmp_path / "runs"
    runs.mkdir()
    with running_panel(write_games(tmp_path, ["Game A"]), runs) as (base, _):
        statuses = [
            get(base + path)[0]
            for path in ("/runs/../secret.txt", "/runs/%2e%2e/secret.txt", "/runs/..%2fsecret.txt")
        ]
    assert all(status == 404 for status in statuses), statuses


def panel_env(with_key: bool = True) -> dict:
    """The panel's environment: this one, with or without a (fake) API key."""
    env = {k: v for k, v in os.environ.items() if k != "GEMINI_API_KEY"}
    if with_key:
        env["GEMINI_API_KEY"] = "AIza-test-key-not-real-654"
    return env


def test_start_shows_the_cost_cap_until_confirmed_then_starts(tmp_path):
    """S5.2.1 AC1 through the server: unconfirmed, the cap and nothing started."""
    config = write_games(tmp_path, ["Game A", "Game B"])
    runs = tmp_path / "runs"
    with running_panel(config, runs, run_module="tests.record_run", env=panel_env()) as (base, _):
        unconfirmed = post(base + "/api/run", {"games": ["Game B"], "demo": True})
        idle = get_json(base + "/api/run/live")
        status, started = post(
            base + "/api/run", {"games": ["Game B"], "demo": True, "confirmed": True}
        )
        running = get_json(base + "/api/run/live")
        post(base + "/api/run/stop", {})
        finished = wait_for_state(base, "finished", timeout_s=10)
    assert unconfirmed[0] == 400 and "$3.00" in unconfirmed[1]["error"]
    assert idle["state"] == "idle"
    assert status == 200
    run_fields = {key: running[key] for key in ("state", "folder", "report")}
    assert run_fields == {"state": "running", "folder": started["folder"], "report": None}
    assert finished["folder"] == started["folder"]
    args = json.loads((runs / started["folder"] / "args.json").read_text(encoding="utf-8"))
    assert args[args.index("--game") + 1] == "Game B"
    assert args[args.index("--play-min") + 1] == "1"


def test_a_second_start_is_refused_while_a_run_is_going(tmp_path):
    """S5.2.1 AC2 through the server."""
    config = write_games(tmp_path, ["Game A"])
    body = {"games": ["Game A"], "demo": False, "confirmed": True}
    with running_panel(
        config, tmp_path / "runs", run_module="tests.record_run", env=panel_env()
    ) as (base, _):
        first, _ = post(base + "/api/run", body)
        second, answer = post(base + "/api/run", body)
        post(base + "/api/run/stop", {})
        wait_for_state(base, "finished", timeout_s=10)
    assert first == 200
    assert second == 409 and "already going" in answer["error"]


def test_no_api_key_is_said_on_start_and_nothing_starts(tmp_path):
    """S5.2.1 AC4 through the server."""
    config = write_games(tmp_path, ["Game A"])
    runs = tmp_path / "runs"
    with running_panel(
        config, runs, run_module="tests.record_run", env=panel_env(with_key=False)
    ) as (base, _):
        status, answer = post(base + "/api/run", {"games": ["Game A"], "confirmed": True})
    assert status == 400 and "GEMINI_API_KEY isn't set" in answer["error"]
    assert not runs.exists()


def test_another_site_or_address_cannot_start_a_run(tmp_path):
    """S5.2.1 (security, docs/design/F5.1.md): a POST from another web page, or with
    another Host (DNS rebinding), is refused, and nothing starts."""
    config = write_games(tmp_path, ["Game A"])
    runs = tmp_path / "runs"
    body = {"games": ["Game A"], "demo": False, "confirmed": True}
    with running_panel(config, runs, run_module="tests.record_run", env=panel_env()) as (base, _):
        other_site = post(base + "/api/run", body, origin="https://example.com")
        other_host = post(base + "/api/run", body, host="attacker.example:8765")
        null_origin = post(base + "/api/run", body, origin="null")
        stop_from_other_site = post(base + "/api/run/stop", {}, origin="https://example.com")
        state = get_json(base + "/api/run/live")["state"]
    assert [other_site[0], other_host[0], null_origin[0], stop_from_other_site[0]] == [403] * 4
    assert state == "idle"
    assert not runs.exists()
