"""Test helpers for the control panel's tests (test_panel*.py, test_f5_*_acceptance.py).

Writes a games config and saved-style run folders (run logs only, plus a
report.html), starts the panel as its own process on a free port, and reads
its pages and JSON with urllib. Built for F5.1.
"""

import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

import psutil

READY_TIMEOUT_S = 15  # uvicorn starts in about 1 s here; generous for a busy PC


def write_games(folder: Path, names: list[str], cost_cap_usd: float = 3.0) -> Path:
    """A games.toml listing names, each a command game (never launched by these tests)."""
    path = folder / "games.toml"
    text = f"cost_cap_usd = {cost_cap_usd}\n"
    for name in names:
        text += f'\n[[games]]\nname = "{name}"\ncommand = ["python", "--version"]\n'
    path.write_text(text, encoding="utf-8")
    return path


def write_run(
    runs_dir: Path,
    folder: str,
    games: list[dict],
    report: bool = True,
) -> Path:
    """A run folder like the run command leaves: one game folder per entry of games.

    Each entry: name, and optionally outcome ("played"), spent_usd, issues (a
    list of issue kinds) and result (False for a game with no result line yet).
    """
    run = runs_dir / folder
    run.mkdir(parents=True)
    for number, game in enumerate(games, start=1):
        game_folder = run / f"{number}-{game['name'].lower().replace(' ', '-')}"
        game_folder.mkdir()
        lines = [{"type": "meta", "game": game["name"], "settings": {}, "versions": {}}]
        for at_s, kind in enumerate(game.get("issues", []), start=60):
            lines.append({"type": "issue", "at_s": float(at_s), "kind": kind, "detail": {}})
        if game.get("result", True):
            lines.append(
                {
                    "type": "result",
                    "outcome": game.get("outcome", "played"),
                    "calls": 30,
                    "spent_usd": game.get("spent_usd", 0.1),
                }
            )
        text = "".join(json.dumps(line) + "\n" for line in lines)
        (game_folder / "run_log.jsonl").write_text(text, encoding="utf-8")
    if report:
        (run / "report.html").write_text(f"<h1>Report {folder}</h1>", encoding="utf-8")
    return run


def free_port() -> int:
    """A port nothing listens on right now."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def get(url: str) -> tuple[int, dict, str]:
    """(status, headers, body) of a GET; an HTTP error's status too, never raises for one."""
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            return (
                response.status,
                dict(response.headers),
                response.read().decode("utf-8", errors="replace"),
            )
    except urllib.error.HTTPError as error:
        with error:  # an HTTPError holds the response open until closed
            return error.code, dict(error.headers), error.read().decode("utf-8", errors="replace")


def listening_addresses(pid: int) -> set[str]:
    """The IP addresses the process and its children listen on. A venv's python.exe on
    Windows is a launcher that runs the real interpreter as its child."""
    parent = psutil.Process(pid)
    addresses = set()
    for process in [parent, *parent.children(recursive=True)]:
        for connection in process.net_connections(kind="inet"):
            if connection.status == psutil.CONN_LISTEN:
                addresses.add(connection.laddr.ip)
    return addresses


def post(url: str, body: dict, origin: str | None = "same", host: str | None = None):
    """(status, answer) of a JSON POST. origin "same" sends the panel's own address, as
    the page does; None sends no Origin; host overrides the Host header."""
    base = url.split("/api/", 1)[0]
    request = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST")
    request.add_header("Content-Type", "application/json")
    if origin is not None:
        request.add_header("Origin", base if origin == "same" else origin)
    if host is not None:
        request.add_header("Host", host)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.loads(response.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as error:
        with error:
            return error.code, json.loads(error.read().decode("utf-8") or "{}")


def wait_for_state(base: str, state: str, timeout_s: float) -> dict:
    """Poll /api/run/live until its state is state; returns that answer."""
    deadline = time.monotonic() + timeout_s
    answer: dict = {}
    while time.monotonic() < deadline:
        answer = get_json(base + "/api/run/live")
        if answer["state"] == state:
            return answer
        time.sleep(0.5)
    raise AssertionError(f"not {state} within {timeout_s} s: {answer}")


def get_json(url: str) -> dict:
    status, _, body = get(url)
    assert status == 200, f"{url}: {status} {body}"
    return json.loads(body)


@contextmanager
def running_panel(
    config: Path,
    runs_dir: Path,
    extra_args: tuple[str, ...] = (),
    run_module: str | None = None,
    env: dict | None = None,
):
    """The panel command started as a process; yields (base_url, process). Stopped after.

    With run_module, the panel starts runs with `python -m <run_module>`
    (tests/fake_panel.py): tests.fake_run or tests.record_run.
    """
    port = free_port()
    command = [sys.executable, "-m", "game_smoke_tester.panel"]
    if run_module:
        command = [sys.executable, "-m", "tests.fake_panel", run_module]
    process = subprocess.Popen(
        [*command, "--port", str(port), "--config", str(config), "--runs-dir", str(runs_dir),
         *extra_args],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
        env=env,
    )  # fmt: skip
    base = f"http://127.0.0.1:{port}"
    try:
        wait_until_ready(base, process)
        yield base, process
    finally:
        stop_tree(process)


def stop_tree(process: subprocess.Popen) -> None:
    """Stop the process and its children: stopping a venv's python.exe launcher alone
    leaves the real interpreter, and the panel with it, running."""
    try:
        children = psutil.Process(process.pid).children(recursive=True)
    except psutil.NoSuchProcess:
        children = []
    for child in children:
        child.kill()
    process.kill()
    process.wait(timeout=10)
    psutil.wait_procs(children, timeout=10)
    if process.stdout:
        process.stdout.close()


def wait_until_ready(base: str, process: subprocess.Popen) -> None:
    """Wait for the panel to answer, or fail with its output if it ended first."""
    deadline = time.monotonic() + READY_TIMEOUT_S
    while time.monotonic() < deadline:
        if process.poll() is not None:
            output = process.stdout.read() if process.stdout else ""
            raise AssertionError(f"the panel ended with {process.returncode}:\n{output}")
        try:
            with urllib.request.urlopen(base + "/", timeout=1):
                return
        except urllib.error.URLError, ConnectionError, TimeoutError:
            time.sleep(0.2)
    raise AssertionError(f"the panel didn't answer within {READY_TIMEOUT_S} s")
