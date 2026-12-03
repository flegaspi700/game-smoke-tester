"""Tests for the control panel's server (panel.py): where it listens, a port in use, a page
with nothing from the internet, and the routes that read games and runs.

Each test starts `python -m game_smoke_tester.panel` as a process on a free port
(tests/panel_helpers.py). Built for S5.1.1 and S5.1.2.
"""

import re
import socket
import subprocess
import sys

from tests.panel_helpers import get, listening_addresses, running_panel, write_games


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
