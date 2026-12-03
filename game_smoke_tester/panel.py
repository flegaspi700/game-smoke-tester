"""The control panel: a page on this PC to see the games and past runs (and, later, start
and watch runs) without the command line.

`uv run --env-file .env python -m game_smoke_tester.panel` starts a FastAPI app under
uvicorn, bound to 127.0.0.1 only, and serves one page (panel_page/index.html) and a
few JSON routes. The routes read games.toml and the run folders through panel_data.py;
the run folders themselves are served under /runs, so the reports open with their
videos and screenshots. Design: docs/design/F5.1.md; decision 2026-12-03 (FastAPI and
uvicorn, polling, a separate run process).

Built for S5.1.1 (the server) and S5.1.2 (games and past runs).
"""

import argparse
import logging
import socket
import sys
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from game_smoke_tester import panel_data

HOST = "127.0.0.1"  # this PC only (S5.1.1 AC1): never 0.0.0.0
DEFAULT_PORT = 8765  # unused by anything else here; --port changes it
DEFAULT_CONFIG = Path("games.toml")
RUNS_DIR = Path("runs")  # the same folder the run command writes to (run.RUNS_DIR)
PAGE_FILE = Path(__file__).parent / "panel_page" / "index.html"

# The browser may load only from the panel itself (S5.1.1 AC3). Inline script and
# style are allowed because the page and the reports keep theirs inline.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline'; img-src 'self'; media-src 'self'; "
    "frame-ancestors 'none'"
)

log = logging.getLogger("game_smoke_tester.panel")


def create_app(config_path: Path, runs_dir: Path = RUNS_DIR) -> FastAPI:
    """The panel's app: the page, the JSON routes and the run folders' files."""
    # No /docs or /redoc: FastAPI's API pages load their scripts from the internet.
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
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
    def runs() -> dict:
        return {"runs": panel_data.list_runs(runs_dir)}

    # Starlette's StaticFiles refuses paths that lead outside runs_dir.
    app.mount("/runs", StaticFiles(directory=runs_dir, check_dir=False), name="runs")
    return app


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


def main(argv: list[str]) -> int:
    """Start the panel and serve until Ctrl+C; returns the exit code (1: couldn't start)."""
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
    app = create_app(args.config, args.runs_dir)
    log.info("Panel: http://%s:%d (open it in your browser; Ctrl+C stops it)", HOST, args.port)
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    server.run(sockets=[sock])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
