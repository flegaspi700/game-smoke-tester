"""The run command: one command runs the whole test for the games in a config.

`uv run --env-file .env python -m game_smoke_tester games.toml` (see
__main__.py). Checks the config and the API key before creating anything,
makes the run folder (runs/<time>/, with tester.log), plugs the controller in
once for the run, and runs every game in turn, each in its own folder:
launch, capture, agent (F1.4), always close. Every way a game ends writes its
result line, with that game's own model calls and spend; a game's crash or
failed launch is its result, and the run moves on.
Exit codes: 0 the run finished, 1 it couldn't start or a game hit a tester
error, 130 Ctrl+C (which ends the run: no more games start).
The control panel (panel_run.py) starts this same command with options to run
only some games (--game), play a set time (--play-min, its demo run) and stop
when a file appears (--stop-file), which ends the run exactly as Ctrl+C does.
Decisions 2026-11-24 (run command); design docs/design/F1.5.md.

Built for S1.5.1 and S1.5.2; every game in turn for S1.6.1; skipping at the cap for S1.6.3,
and once the model is unavailable (its 4th 503 in the run) for S1.9.2;
the video (Recorder) for S3.1.1; the report for S3.2.2;
frame times (FrameTimeRecorder) for S2.2.1, their lines and summary for S2.2.2;
the crash and hang watchdog (Watchdog) for S2.1.1; video lag issues for B5;
the freeze and black-screen watch (PictureWatch) for S2.3.1 and S2.3.2;
the control panel's options (--game, --play-min, --stop-file, --runs-dir) for S5.2.1;
a note when the game couldn't be brought to the front for S5.2.2.
"""

import _thread
import argparse
import dataclasses
import logging
import os
import platform
import re
import threading
import time
from collections.abc import Callable
from pathlib import Path

from game_smoke_tester import __version__
from game_smoke_tester.agent import Budget, PlayState, StopSignal, run_agent
from game_smoke_tester.capture import WindowCapture
from game_smoke_tester.config import ConfigError, GameConfig, RunConfig, load_config
from game_smoke_tester.controller import Controller, ControllerError
from game_smoke_tester.frame_rate import FrameTimeRecorder, summarise
from game_smoke_tester.launcher import (
    LaunchedGame,
    LaunchError,
    close,
    end_processes,
    launch,
    leftovers,
)
from game_smoke_tester.picture_watch import PictureWatch
from game_smoke_tester.recorder import Recorder
from game_smoke_tester.report import build_report
from game_smoke_tester.run_log import REDACTED, RunLog
from game_smoke_tester.vision import API_KEY_VARIABLE, MODEL, Decider
from game_smoke_tester.watchdog import Watchdog

EXIT_OK, EXIT_FAILED, EXIT_STOPPED = 0, 1, 130
RUNS_DIR = Path("runs")
VIDEO_FILE = "video.mp4"
SKIPPED_CAP = "skipped: cost cap"
SKIPPED_UNAVAILABLE = "skipped: model unavailable"  # S1.9.2
NOT_IN_FRONT = (
    "The game isn't in front: click its window, or the controller's input may go elsewhere"
)
STOP_CHECK_EVERY_S = 0.5  # the panel's Stop takes effect within this (guessed: feels instant)

log = logging.getLogger("game_smoke_tester")


class RedactingFormatter(logging.Formatter):
    """A formatter that replaces the API key wherever it appears, tracebacks included."""

    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)
        secret = os.environ.get(API_KEY_VARIABLE)
        return text.replace(secret, REDACTED) if secret else text


def main(
    argv: list[str],
    make_decider: Callable[[], Decider] = Decider,
    runs_dir: Path = RUNS_DIR,
) -> int:
    """Run the games in the config named in argv; returns the exit code.

    make_decider and runs_dir are for the end-to-end tests: a fake model and
    a temporary runs folder.
    """
    parser = argparse.ArgumentParser(
        prog="python -m game_smoke_tester",
        description="Smoke-test the PC Game Pass games listed in a config.",
    )
    parser.add_argument("config", type=Path, help="the games config, e.g. games.toml")
    parser.add_argument(
        "--game", action="append", default=[], metavar="NAME",
        help="run only this game (repeat for more); default: every game",
    )  # fmt: skip
    parser.add_argument(
        "--play-min", type=positive_minutes, metavar="N",
        help="play each game N minutes, whatever the config says",
    )  # fmt: skip
    parser.add_argument(
        "--stop-file", type=Path, metavar="PATH",
        help="stop the run, as Ctrl+C does, when this file appears (the panel's Stop)",
    )  # fmt: skip
    parser.add_argument("--runs-dir", type=Path, help="where run folders go; default runs")
    args = parser.parse_args(argv)
    runs_dir = args.runs_dir or runs_dir

    console = attach_handler(logging.StreamHandler(), logging.INFO, "%(asctime)s %(message)s")
    try:
        try:
            config = select_games(load_config(args.config), args.game, args.play_min)
        except ConfigError as error:
            log.error("Bad config: %s", error)
            return EXIT_FAILED
        if not os.environ.get(API_KEY_VARIABLE):
            log.error(
                "%s isn't set: put it in .env and run "
                "`uv run --env-file .env python -m game_smoke_tester %s`",
                API_KEY_VARIABLE,
                args.config,
            )
            return EXIT_FAILED

        run_folder = make_run_folder(runs_dir)
        file_log = attach_handler(
            logging.FileHandler(run_folder / "tester.log", encoding="utf-8"),
            logging.DEBUG,
            "%(asctime)s %(levelname)s %(name)s: %(message)s",
        )
        try:
            with StopFileWatch(args.stop_file):
                return run(config, run_folder, make_decider)
        finally:
            write_report(run_folder)
            detach_handler(file_log)
    finally:
        detach_handler(console)


def positive_minutes(text: str) -> float:
    """--play-min's value: a number of minutes above 0."""
    minutes = float(text)
    if not minutes > 0:
        raise argparse.ArgumentTypeError(f"must be above 0, not {text}")
    return minutes


def select_games(config: RunConfig, names: list[str], play_min: float | None) -> RunConfig:
    """The config with only the named games (all if none), in the config's order, each
    playing play_min minutes if given. A name not in the config is a ConfigError."""
    games = config.games
    if names:
        known = [game.name for game in games]
        for name in names:
            if name not in known:
                raise ConfigError(
                    f"no game named '{name}' in the config (it has: {', '.join(known)})"
                )
        games = [game for game in games if game.name in names]
    if play_min is not None:
        games = [dataclasses.replace(game, play_time_min=play_min) for game in games]
    return dataclasses.replace(config, games=games)


class StopFileWatch:
    """While the with block runs, checks for the stop file every STOP_CHECK_EVERY_S, and
    when it appears raises KeyboardInterrupt in the main thread: the run then ends
    exactly as on Ctrl+C (S1.5.2): the game closed, the pad unplugged, the result
    written, no more games started. Does nothing when path is None."""

    def __init__(self, path: Path | None):
        self.path = path
        self._done = threading.Event()
        self._lock = threading.Lock()  # no interrupt once the with block is ending
        self._thread: threading.Thread | None = None

    def __enter__(self) -> StopFileWatch:
        if self.path is not None:
            self._thread = threading.Thread(target=self._watch, name="stop-file", daemon=True)
            self._thread.start()
        return self

    def _watch(self) -> None:
        while not self._done.wait(STOP_CHECK_EVERY_S):
            if self.path.exists():
                with self._lock:
                    if not self._done.is_set():
                        self._done.set()
                        log.warning("Stop asked for (%s): stopping as on Ctrl+C", self.path)
                        _thread.interrupt_main()
                return

    def __exit__(self, *exc) -> None:
        with self._lock:
            self._done.set()
        if self._thread is not None:
            self._thread.join()


def run(config: RunConfig, run_folder: Path, make_decider: Callable[[], Decider]) -> int:
    """Plug the controller in, run every game in turn, and report the spend.

    A game's own problems (a crash, not launching) are its result and the run
    moves on. Returns the exit code: 1 if any game hit a tester error.
    """
    log.info("Run folder: %s", run_folder)
    budget = Budget.for_run(config)
    outcomes: list[str] = []
    previous: tuple[GameConfig, LaunchedGame] | None = None
    try:
        with Controller() as controller:  # once per run, before any game starts (F1.3)
            for number, game in enumerate(config.games, start=1):
                if budget.exhausted:  # the cap covers the whole run (S1.6.3)
                    outcomes.append(skip_game(number, game, run_folder, budget, SKIPPED_CAP))
                    previous = None
                    continue
                if budget.model_unavailable:  # its 4th 503 in the run (S1.9.2)
                    outcomes.append(
                        skip_game(number, game, run_folder, budget, SKIPPED_UNAVAILABLE)
                    )
                    previous = None
                    continue
                outcome, launched = run_game(
                    number, game, run_folder, controller, budget, make_decider, previous
                )
                outcomes.append(outcome)
                previous = (game, launched) if launched is not None else None
    except ControllerError as error:
        log.error("%s", error)
        return EXIT_FAILED
    except KeyboardInterrupt:
        log.warning("Stopped with Ctrl+C: game closed, controller unplugged")
        return EXIT_STOPPED
    finally:
        log.info(
            "Model calls: %d, spent $%.3f (cap $%.2f)",
            budget.calls,
            budget.spent_usd,
            budget.cap_usd,
        )
    return EXIT_FAILED if "tester error" in outcomes else EXIT_OK


def run_game(
    number: int,
    game: GameConfig,
    run_folder: Path,
    controller: Controller,
    budget: Budget,
    make_decider: Callable[[], Decider],
    previous: tuple[GameConfig, LaunchedGame] | None = None,
) -> tuple[str, LaunchedGame | None]:
    """Launch, play and close one game in its own folder; returns its outcome and launch.

    It starts from a clean slate (S1.6.2): anything previous (the game
    before, and its launch) left running is ended and noted, and every
    controller input is released. However the game ends, it's closed and its
    result line written: Ctrl+C ("stopped by user") is then re-raised; any
    other error is logged with its traceback and returned as "tester error".
    The launch is None if the game didn't launch.
    """
    folder = run_folder / f"{number}-{slug(game.name)}"
    folder.mkdir()
    budget.start_game()
    with RunLog(folder / "run_log.jsonl") as run_log:
        run_log.meta(game.name, settings(game, budget), versions())
        if previous is not None:
            end_leftovers(*previous, run_log)
        controller.release_all()  # nothing held from before, whatever happened (S1.6.2)
        log.info("Launching %s", game.name)
        try:
            launched = launch(game)
        except LaunchError as error:
            outcome = f"didn't launch: {error}"
            log.warning("%s", outcome)
            run_log.result(
                outcome=outcome, calls=budget.game_calls, spent_usd=budget.game_spent_usd
            )
            return outcome, None
        if not launched.in_front:  # the panel's Start was the last click (S5.2.2)
            log.warning("%s isn't in front: click its window", game.name)
            run_log.note(NOT_IN_FRONT)
        video: dict = {}
        frame_times: FrameTimeRecorder | None = None
        try:
            with (
                WindowCapture(launched.hwnd) as capture,
                Recorder(capture, folder / VIDEO_FILE) as recorder,
            ):
                video = (
                    {"video": VIDEO_FILE}
                    if recorder.not_recorded is None
                    else {"video_not_recorded": recorder.not_recorded}
                )
                # Session time starts with the video, or now if there's no video.
                started = recorder.started if recorder.started is not None else time.monotonic()
                stop = StopSignal()  # set by the watchdog on a crash or hang
                play_state = PlayState()  # what the agent is doing, for the picture watch
                with (
                    FrameTimeRecorder(launched.pid, folder, started) as frame_times,
                    Watchdog(launched, run_log, stop, started),  # ends before the game is closed
                    PictureWatch(capture, run_log, play_state, started) as picture_watch,
                ):
                    log.info("Agent playing %s", game.name)
                    outcome = run_agent(
                        game, capture, controller, budget, run_log, stop, make_decider(),
                        started=started, result_extra=video,
                        on_end=lambda play_from_s, play_to_s: (
                            picture_watch.stop()  # its issues go before the result line
                            or write_video_lags(recorder, run_log)
                            or fps_fields(frame_times, run_log, play_from_s, play_to_s)
                        ),
                        play_state=play_state,
                    ).outcome  # fmt: skip
        except KeyboardInterrupt:
            log.warning("Ctrl+C: stopping %s", game.name)
            run_log.result(
                outcome="stopped by user",
                calls=budget.game_calls,
                spent_usd=budget.game_spent_usd,
                **video,
                **fps_fields(frame_times, run_log),
            )
            raise
        except Exception as error:
            outcome = "tester error"
            log.exception("Tester error while running %s", game.name)
            run_log.result(
                outcome=outcome,
                calls=budget.game_calls,
                spent_usd=budget.game_spent_usd,
                error=f"{type(error).__name__}: {error}",
                **video,
                **fps_fields(frame_times, run_log),
            )
        finally:
            log.info("Closing %s", game.name)
            closed = close(launched)
            if closed.forced:
                log.warning("%s ignored the close request: ended it after 15 s", game.name)
            controller.release_all()
    log.info("%s: %s", game.name, outcome)
    return outcome, launched


def skip_game(number: int, game: GameConfig, run_folder: Path, budget: Budget, why: str) -> str:
    """Record game as not started: its own folder, a meta line and a result line. Returns why."""
    folder = run_folder / f"{number}-{slug(game.name)}"
    folder.mkdir()
    budget.start_game()
    with RunLog(folder / "run_log.jsonl") as run_log:
        run_log.meta(game.name, settings(game, budget), versions())
        run_log.result(outcome=why, calls=0, spent_usd=0.0)
    log.warning("%s: %s (spent $%.3f of $%.2f)", game.name, why, budget.spent_usd, budget.cap_usd)
    return why


def end_leftovers(game: GameConfig, launched: LaunchedGame, run_log: RunLog) -> None:
    """End whatever the previous game left running, and note it in this game's run log."""
    found = leftovers(launched, game)
    if launched.job is not None:
        launched.job.close()  # its kill-on-close ends anything still in it
    if not found:
        return
    names = ", ".join(f"{p.name()} {p.pid}" for p in found if p.is_running())
    end_processes(found)
    text = f"Ended {len(found)} process(es) left running by {game.name}: {names}"
    log.warning("%s", text)
    run_log.note(text)


def write_video_lags(recorder: Recorder, run_log: RunLog) -> None:
    """Write each stretch the video ran late as a "video_lag" issue (B5), before the result."""
    for lag in recorder.lags_so_far():
        detail = {"duration_s": lag.duration_s, "max_behind_s": lag.max_behind_s}
        run_log.issue(lag.at_s, "video_lag", detail)


def fps_fields(
    frame_times: FrameTimeRecorder | None,
    run_log: RunLog,
    play_from_s: float | None = None,
    play_to_s: float | None = None,
) -> dict:
    """Stop the frame times, write the fps lines and issues, and return the result line's
    fields: {"fps": summary} or {"fps_not_recorded": reason}.

    Without play_to_s the session was cut short (Ctrl+C, a tester error): the
    fps lines are still written for the chart, but nothing is judged.
    frame_times is None if the session broke before frame times started.
    """
    if frame_times is None:
        return {"fps_not_recorded": "the session ended before frame times started"}
    frames = frame_times.stop()
    if frame_times.not_recorded:
        return {"fps_not_recorded": frame_times.not_recorded}
    cut_short = play_to_s is None
    numbers = summarise(frames, None if cut_short else play_from_s, play_to_s or 0.0)
    for line in numbers.seconds:
        run_log.fps(**line)
    for at_s, kind, detail in numbers.issues:
        run_log.issue(at_s, kind, detail)
    if cut_short:
        return {"fps_not_recorded": "run stopped before the end"}
    if numbers.summary is None:
        return {"fps_not_recorded": numbers.not_enough_data}
    return {"fps": numbers.summary}


def write_report(run_folder: Path) -> None:
    """Build report.html however the run ended; a failure is logged, never raised."""
    try:
        build_report(run_folder)
    except Exception:
        log.exception(
            "Couldn't build the report: rebuild it with python -m %s %s",
            "game_smoke_tester.report",
            run_folder,
        )


def settings(game: GameConfig, budget: Budget) -> dict:
    return {
        "play_time_min": game.play_time_min,
        "menu_timeout_min": game.menu_timeout_min,
        "cost_cap_usd": budget.cap_usd,
        "model": MODEL,
    }


def versions() -> dict:
    return {"tester": __version__, "python": platform.python_version()}


def slug(name: str) -> str:
    """A folder-safe version of a game's name: "South of Midnight" -> "south-of-midnight"."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "game"


def make_run_folder(runs_dir: Path) -> Path:
    """runs_dir/<YYYYMMDD-HHMMSS>, with -2, -3... if a run started in the same second."""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    folder, n = runs_dir / stamp, 1
    while folder.exists():
        n += 1
        folder = runs_dir / f"{stamp}-{n}"
    folder.mkdir(parents=True)
    return folder


def attach_handler(handler: logging.Handler, level: int, fmt: str) -> logging.Handler:
    handler.setLevel(level)
    handler.setFormatter(RedactingFormatter(fmt, datefmt="%H:%M:%S"))
    log.addHandler(handler)
    log.setLevel(logging.DEBUG)
    return handler


def detach_handler(handler: logging.Handler) -> None:
    log.removeHandler(handler)
    handler.close()
