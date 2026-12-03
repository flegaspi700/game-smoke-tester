"""The control panel: a page on this PC to see the games and past runs (and, later, start
and watch runs) without the command line.

`uv run --env-file .env python -m game_smoke_tester.panel` starts a FastAPI app under
uvicorn, bound to 127.0.0.1 only, and serves one page (panel_page/index.html) and a
few JSON routes. The routes read games.toml and the run folders through panel_data.py;
the run folders themselves are served under /runs, so the reports open with their
videos and screenshots. Design: docs/design/F5.1.md; decision 2026-12-03 (FastAPI and
uvicorn, polling, a separate run process).

Starting, following and stopping a run is panel_run.py's job. Every request must be
addressed to the panel itself (its Host), and a POST from a page must come from the
panel's own page (its Origin): another web site open in the browser can't start a
paid run, or read the runs by DNS rebinding.

Built for S5.1.1 (the server), S5.1.2 (games and past runs), S5.2.1 (start and stop
a run) and S5.3.1 (the live feed).
"""

import argparse
import logging
import socket
import sys
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from game_smoke_tester import panel_data
from game_smoke_tester.panel_run import RunManager, RunRefused

HOST = "127.0.0.1"  # this PC only (S5.1.1 AC1): never 0.0.0.0
DEFAULT_PORT = 8765  # unused by anything else here; --port changes it
DEFAULT_CONFIG = Path("games.toml")
RUNS_DIR = Path("runs")  # the same folder the run command writes to (run.RUNS_DIR)
PAGE_FILE = Path(__file__).parent / "panel_page" / "index.html"
RUN_COMMAND = [sys.executable, "-m", "game_smoke_tester"]  # the run command (run.py)

# The browser may load only from the panel itself (S5.1.1 AC3). Inline script and
# style are allowed because the page and the reports keep theirs inline.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline'; img-src 'self'; media-src 'self'; "
    "frame-ancestors 'none'"
)

log = logging.getLogger("game_smoke_tester.panel")


def create_app(
    config_path: Path,
    runs_dir: Path = RUNS_DIR,
    run_command: list[str] | None = None,
    port: int = DEFAULT_PORT,
) -> FastAPI:
    """The panel's app: the page, the JSON routes and the run folders' files.

    run_command starts a run (tests pass a fake-model one); port is the panel's
    own, for checking that requests are addressed to it.
    """
    runs = RunManager(config_path, runs_dir, run_command or RUN_COMMAND)
    own_hosts = {f"{HOST}:{port}", f"localhost:{port}"}
    own_origins = {f"http://{host}" for host in own_hosts}
    # No /docs or /redoc: FastAPI's API pages load their scripts from the internet.
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def guard_and_secure(request: Request, call_next):
        refused = foreign_request(request, own_hosts, own_origins)
        if refused:
            log.warning("Refused %s %s: %s", request.method, request.url.path, refused)
            return JSONResponse({"error": refused}, status_code=403)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/", response_class=HTMLResponse)
    def page() -> str:
        return PAGE_FILE.read_text(encoding="utf-8")

    @app.get("/api/games")
    def games() -> dict:
        return panel_data.games_answer(config_path, runs_dir)

    @app.get("/api/runs")
    def past_runs() -> dict:
        return {"runs": panel_data.list_runs(runs_dir)}

    @app.post("/api/run")
    async def start_run(request: Request):
        try:
            body = await request.json()
        except ValueError:
            body = None
        if not isinstance(body, dict):
            return JSONResponse({"error": "Send the games to run as JSON"}, status_code=400)
        try:
            return runs.start(
                body.get("games"),
                demo=body.get("demo") is True,
                confirmed=body.get("confirmed") is True,
            )
        except RunRefused as refused:
            return JSONResponse({"error": str(refused)}, status_code=refused.status)

    @app.post("/api/run/stop")
    def stop_run() -> dict:
        return {"stopping": runs.stop()}

    @app.get("/api/run/live")
    def run_state(after: int = 0) -> dict:
        """The run's state and, while it has a folder, its live feed from line after on."""
        state = runs.state()
        if state["folder"] is None:
            return {**state, **panel_data.live_feed(runs_dir / "no run yet", 0)}
        feed = panel_data.live_feed(runs_dir / state["folder"], max(0, after))
        if state["state"] != "running":
            feed["calling_for_s"] = None  # a run killed mid-call isn't asking anymore
        return {**state, **feed}

    # Starlette's StaticFiles refuses paths that lead outside runs_dir.
    app.mount("/runs", StaticFiles(directory=runs_dir, check_dir=False), name="runs")
    return app


def foreign_request(request: Request, own_hosts: set[str], own_origins: set[str]) -> str | None:
    """Why a request isn't the panel's own, or None if it is: its Host must be the
    panel's address (DNS rebinding sends another name), and a POST's Origin, when the
    browser sends one, the panel's own page (another web site sends its own, a
    sandboxed page "null")."""
    if request.headers.get("host") not in own_hosts:
        return "addressed to another host"
    origin = request.headers.get("origin")
    if request.method == "POST" and origin is not None and origin not in own_origins:
        return f"sent from another page ({origin})"
    return None


def bind(port: int) -> socket.socket | None:
    """A socket bound to 127.0.0.1:port, or None if the port is taken.

    Bound here, not by uvicorn, so a port in use is a plain message (S5.1.1
    AC2) and the address can't be anything but 127.0.0.1. No SO_REUSEADDR: on
    Windows it would let the panel share a port another program holds.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind((HOST, port))
    except OSError:
        sock.close()
        return None
    return sock


def main(argv: list[str], run_command: list[str] | None = None) -> int:
    """Start the panel and serve until Ctrl+C; returns the exit code (1: couldn't start).

    run_command is for the tests (tests/fake_panel.py): a fake-model run command.
    """
    parser = argparse.ArgumentParser(
        prog="python -m game_smoke_tester.panel",
        description="A page on this PC to see the games and past runs.",
    )
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="default 8765")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="the games config")
    parser.add_argument("--runs-dir", type=Path, default=RUNS_DIR, help="the run folders")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")

    sock = bind(args.port)
    if sock is None:
        log.error(
            "Port %d is already in use: start the panel on another one with --port, "
            "such as --port %d",
            args.port,
            args.port + 1,
        )
        return 1
    app = create_app(args.config, args.runs_dir, run_command, args.port)
    log.info("Panel: http://%s:%d (open it in your browser; Ctrl+C stops it)", HOST, args.port)
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    server.run(sockets=[sock])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
