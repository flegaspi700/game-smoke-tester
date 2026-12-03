"""The control panel's one run: starting the run command for the picked games, knowing
whether it's still going, and stopping it.

panel.py's routes call a RunManager. A run is the same command as on the command
line (`python -m game_smoke_tester`), started as its own process with --game,
--play-min (a demo run), --stop-file and --runs-dir (run.py), so all of the run
command's cleanup applies. What the panel knows about its run is kept in
runs/.panel-run.json (the process, its start time, the run folder and the stop
file), so a panel restarted mid-run still knows the run and can stop it. Design:
docs/design/F5.1.md; decision 2026-12-03 (a separate run process).

Built for S5.2.1.
"""

import json
import logging
import os
import subprocess
import threading
import time
from collections.abc import Mapping
from pathlib import Path

import psutil

from game_smoke_tester.config import ConfigError, load_config
from game_smoke_tester.panel_data import report_link, run_folders

API_KEY_VARIABLE = "GEMINI_API_KEY"  # as vision.API_KEY_VARIABLE (not imported: it loads the SDK)
DEMO_PLAY_MIN = 1  # S5.2.1 AC1: a demo run is "about 1 minute of play"
# The run command makes its folder after loading the SDK and checking the config: about
# 3 s on this PC (measured); 20 s for a busy one.
FOLDER_WAIT_S = 20
STATE_FILE = ".panel-run.json"
STOP_FILE = ".panel-stop"
OUTPUT_FILE = ".panel-run.log"  # the run command's console output, for when it fails to start
OUTPUT_TAIL_CHARS = 1500

log = logging.getLogger("game_smoke_tester.panel")


class RunRefused(Exception):
    """A run that can't start (or a request that can't be met), with the HTTP status to
    answer with and a message that says what to do."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


class RunManager:
    """Starts, follows and stops the panel's one run of the run command."""

    def __init__(
        self,
        config_path: Path,
        runs_dir: Path,
        run_command: list[str],
        environ: Mapping[str, str] | None = None,
    ):
        self.config_path = Path(config_path)
        self.runs_dir = Path(runs_dir)
        self.run_command = run_command
        self.environ = os.environ if environ is None else environ
        self._process: subprocess.Popen | None = None  # this panel's own run, to reap it
        self._lock = threading.Lock()  # one Start at a time

    def start(self, games: list, demo: bool, confirmed: bool) -> dict:
        """Start a run of games (names from the config), normal or a demo run; returns
        {"folder": the run folder's name}. Refused, before anything starts, if a run is
        going (409), there's no API key, the config or the names are wrong, or the cost
        cap wasn't confirmed (400); 500 if the run command ended without starting."""
        with self._lock:
            current = self.state()
            if current["state"] == "running":
                raise RunRefused(
                    409, f"A run is already going ({current['folder']}): stop it or let it end"
                )
            if not self.environ.get(API_KEY_VARIABLE):
                raise RunRefused(
                    400,
                    f"{API_KEY_VARIABLE} isn't set: stop the panel and start it with "
                    "`uv run --env-file .env python -m game_smoke_tester.panel`",
                )
            names, cap_usd = self._check_games(games)
            if not confirmed:
                raise RunRefused(
                    400, f"Confirm first: this run may spend up to ${cap_usd:.2f} on model calls"
                )
            return self._launch(names, demo)

    def _check_games(self, games: list) -> tuple[list[str], float]:
        """The picked names in the config's order, and the run's cost cap."""
        try:
            config = load_config(self.config_path)
        except ConfigError as error:
            raise RunRefused(400, f"Bad games config: {error}") from None
        if not isinstance(games, list) or not games:
            raise RunRefused(400, "Pick at least one game")
        known = [game.name for game in config.games]
        for name in games:
            if name not in known:
                raise RunRefused(400, f"No game named '{name}' in the games config")
        return [name for name in known if name in games], config.cost_cap_usd

    def _launch(self, names: list[str], demo: bool) -> dict:
        """Start the run command and wait for its run folder."""
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        stop_file = self.runs_dir / STOP_FILE
        stop_file.unlink(missing_ok=True)
        before = {folder.name for folder in run_folders(self.runs_dir)}
        command = [*self.run_command, str(self.config_path)]
        for name in names:
            command += ["--game", name]
        if demo:
            command += ["--play-min", str(DEMO_PLAY_MIN)]
        command += ["--stop-file", str(stop_file), "--runs-dir", str(self.runs_dir)]
        output_path = self.runs_dir / OUTPUT_FILE
        with output_path.open("w", encoding="utf-8") as output:
            # Its own process group: Ctrl+C in the panel's console doesn't stop the
            # run; Stop does, through the stop file.
            self._process = subprocess.Popen(
                command, stdout=output, stderr=subprocess.STDOUT,
                env={**os.environ, **self.environ},
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
            )  # fmt: skip
        log.info("Started a run: %s", " ".join(command))
        folder = self._wait_for_folder(before, output_path)
        process = psutil.Process(self._process.pid)
        state = {
            "pid": process.pid,
            "create_time": process.create_time(),
            "folder": folder,
            "stop_file": str(stop_file),
        }
        (self.runs_dir / STATE_FILE).write_text(json.dumps(state), encoding="utf-8")
        return {"folder": folder}

    def _wait_for_folder(self, before: set[str], output_path: Path) -> str:
        """The run folder the new run made; RunRefused if the run command ended first."""
        deadline = time.monotonic() + FOLDER_WAIT_S
        while time.monotonic() < deadline:
            new = [f.name for f in run_folders(self.runs_dir) if f.name not in before]
            if new:
                return new[0]
            if self._process.poll() is not None:
                break
            time.sleep(0.1)
        if self._process.poll() is None:
            self._process.kill()
        self._process.wait()
        tail = output_path.read_text(encoding="utf-8", errors="replace")[-OUTPUT_TAIL_CHARS:]
        raise RunRefused(500, f"The run didn't start:\n{tail.strip()}")

    def state(self) -> dict:
        """{"state": "idle" | "running" | "finished", "folder", "report"}: the panel's last
        run, whether its process is still going, and its report once built."""
        saved = self._saved()
        if saved is None:
            return {"state": "idle", "folder": None, "report": None}
        folder = self.runs_dir / saved["folder"]
        if self._alive(saved):
            return {"state": "running", "folder": saved["folder"], "report": None}
        if self._process is not None and self._process.poll() is not None:
            self._process = None  # reaped
        return {"state": "finished", "folder": saved["folder"], "report": report_link(folder)}

    def stop(self) -> bool:
        """Ask the running run to stop (its stop file); False if no run is going."""
        saved = self._saved()
        if saved is None or not self._alive(saved):
            return False
        Path(saved["stop_file"]).touch()
        log.info("Asked the run in %s to stop", saved["folder"])
        return True

    def wait(self, timeout_s: float) -> None:
        """Wait for this panel's own run process to end (tests and shutdown)."""
        if self._process is not None:
            self._process.wait(timeout=timeout_s)

    def _saved(self) -> dict | None:
        path = self.runs_dir / STATE_FILE
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def _alive(self, saved: dict) -> bool:
        """Is the saved run's process still running (the same one, not a reused id)?"""
        if self._process is not None and self._process.pid == saved["pid"]:
            # Our own child: its handle keeps an ended process listed, so ask it.
            return self._process.poll() is None
        try:
            process = psutil.Process(saved["pid"])
            return process.create_time() == saved["create_time"] and process.is_running()
        except psutil.NoSuchProcess:
            return False
