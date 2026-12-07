# Architecture

How the system is put together. Rules for this file and its diagrams: the
standard's `decisions.md` → Architecture docs and diagrams. Diagrams must
match the code: update them in the same change.

**Status: planned.** No code exists yet. This is the intended structure
from the Phase 1 and 2 breakdown. Each feature's design
(`docs/design/<ID>.md`) settles its part. When a feature is done, its
lasting parts are written back here, and this file then describes the
code.

## Overview

A batch job run from the command line. The owner lists games in a config
file and runs one command. For each game in turn, the tester launches it
and finds its window. An agent loop then captures the screen, asks a vision
model for the next controller action, and presses it on a virtual Xbox
controller, first to reach gameplay and then to play for a set time.
Meanwhile, watchdogs check for crashes and hangs, a monitor records frame
times, and a recorder keeps a video and a run log. Then the game is closed.
At the end, a report is built from the run folder. Nothing runs between
runs. All that persists is the config file and one run folder per run,
holding the video, the run log, screenshots, frame times and
`report.html`.

### System context

```mermaid
flowchart LR
    owner(["Owner"])
    tester["Game Smoke Tester"]
    games[("Installed PC Game Pass games")]
    model[("Vision model API")]
    pad[("Virtual controller driver")]
    ftool[("Frame-time tool")]
    runs[("Run folders on disk")]

    owner -- "games config, run command" --> tester
    tester -- "launch and close" --> games
    games -- "window pictures, process state" --> tester
    tester -- "screenshot and recent actions" --> model
    model -- "next action and reason" --> tester
    tester -- "button and stick input" --> pad
    pad -- "Xbox controller input" --> games
    ftool -- "frame times" --> tester
    tester -- "video, run log, report" --> runs
    runs -- "report.html" --> owner
```

### Components

```mermaid
flowchart LR
    run["Run command"]
    launch["Launcher"]
    game[("Game")]
    cap["Screen capture"]
    agent["Agent loop"]
    pad["Controller"]
    dogs["Watchdogs"]
    fps["Frame-rate monitor"]
    rec["Recorder"]
    report["Report builder"]

    run -- "game to test" --> launch
    launch -- "start and close" --> game
    launch -- "process and window" --> run
    game -- "window pictures" --> cap
    cap -- "screenshots" --> agent
    agent -- "actions" --> pad
    pad -- "controller input" --> game
    game -- "process and window state" --> dogs
    dogs -- "stop on crash or hang" --> agent
    game -- "frame times" --> fps
    agent -- "steps" --> rec
    dogs -- "issues" --> rec
    fps -- "FPS and frame drops" --> rec
    rec -- "run folder" --> report
```

The vision model API sits behind the agent loop, and the video encoder
behind the recorder. They're left off this diagram to keep it readable.

### One game's session

The states each game goes through. Every path ends in Closing, so the game
is always closed and the controller always released (NFR2).

```mermaid
stateDiagram-v2
    [*] --> Launching
    Launching --> ReachingGameplay: window found
    Launching --> Closing: no window before timeout
    ReachingGameplay --> Playing: gameplay seen twice in a row
    ReachingGameplay --> Closing: menu timeout, cost cap, agent error
    Playing --> Closing: play time done, cost cap, agent error
    ReachingGameplay --> Closing: crash or hang
    Playing --> Closing: crash or hang
    Closing --> [*]: result written
```

Ctrl+C or an unexpected error from any state also goes to Closing
(S1.5.2).

## Components

### Run command (F1.5, F1.6)

Built (F1.5): `game_smoke_tester/run.py` (`python -m game_smoke_tester
games.toml`). Checks the config and the API key before creating anything,
creates the run folder (`runs/<time>/` with `tester.log` and a folder per
game), plugs the controller in once, runs every game in turn (F1.6), and
makes sure cleanup happens however the run ends. Each game starts from a
clean slate: leftovers of the one before ended and noted, inputs released.
A game's crash or failed launch is its result and the run moves on; each result line has that
game's own model calls and spend. Exit codes: 0 finished, 1 couldn't
start or a game hit a tester error, 130 Ctrl+C (no more games start).

### Launcher (F1.2)

Built (F1.2): `game_smoke_tester/launcher.py`. Starts a game from its
launch target, finds the game's own window (not a launcher's or splash
screen's), and closes the game at the end, forcing it after 15 s if
needed. Returns the process and window, or a reason it couldn't. A Game
Pass app ID is started through `explorer.exe shell:AppsFolder` and the
game found by its exe name; a command is tracked through a Windows job
object. The main window is the largest visible one of at least 640 × 360
owned by the game, stable for 3 s. Every launch's job has "kill on job
close" and stays open for the session (a Game Pass game is added to it once
found), so a tester killed outright doesn't leave the game running (S1.5.3).
PresentMon runs in a job of its own for the same reason.

### Screen capture (F1.4)

Built (F1.4): `game_smoke_tester/capture.py`. Windows Graphics Capture
(`windows-capture`) on the launcher's window handle, about 10 frames a
second, keeping only the latest. Grabs the window's content area (no title
bar) and scales it to at most 1,024 px wide. Returns an image, or "no
frame" with the reason. The picture watchdogs (F2.3) can use these frames.

### Agent loop (F1.4)

Built (F1.4): `game_smoke_tester/agent.py` (the loop, `Budget`,
`StopSignal`) and `vision.py` (the model call). Captures a screenshot,
sends it with the goal and the last 5 steps to Gemini 4 Hydrogen (Gemini 3.8
Flash until S1.8.2), turns the
JSON reply into an action, a reason and a screen type (anything unusable
becomes a 1 s wait), and has the controller perform the action. Two
gameplay readings in a row switch the goal from reaching gameplay to
playing; Start and Back are refused while playing. Tracks the menu
timeout, the play time and the cost cap, and stops when a watchdog sets the
stop signal. While playing (F1.7), the prompt also carries the game's
`play_hint`, the target the model named and keeps until it's reached or
abandoned, and a "seems stuck" notice when the last 3 moves each changed
under 10% of the screen.

### Controller (F1.3)

Built (F1.3): `game_smoke_tester/controller.py`. A virtual Xbox 360 pad
(`vgamepad` on ViGEmBus) with a small set of actions: press, hold, push a
stick (8 directions), wait. Checks every action before performing it.
Plugged in once per run, with up to 3 tries; releases all inputs and
unplugs itself however the program ends.

### Watchdogs (F2.1, F2.3)

Watch the game's process and window for a crash (it exits by itself) or a
hang ("not responding" for 5 s or more). In Phase 2, they also watch for a
frozen picture or a black screen. Each issue gets recorded, and the agent
loop is stopped on a crash or hang.
Built (F2.1, `docs/design/F2.1.md`): `game_smoke_tester/watchdog.py`
waits on the game's process (any exit before the session ends is a crash)
and pings its window twice a second (`WM_NULL`, 0.5 s timeout; unanswered
for 5 s is a hang, B6). A hang gets 30 s to recover before the session
stops. Stopped before the tester closes the game, so that close is never a
crash.
Built (F2.3): `game_smoke_tester/picture_watch.py` takes the latest
captured picture twice a second during play, on its own thread. A picture
that changes over under 0.1% of its pixels for 10 s while the agent sends
input (not on a menu or loading screen) is a freeze; 98% or more of the
pixels near-black for 10 s is a black screen. The agent loop shares what
it's doing through `agent.PlayState`. Each is written once, with its start
and duration, before the game's result line; play goes on.

### Frame-rate monitor (F2.2)

Collects the time of each frame the game presents, then works out FPS per
second, average FPS, 1% low, frame drops and stutters for the play period.
Built (F2.2, `docs/design/F2.2.md`): `game_smoke_tester/frame_rate.py`
runs PresentMon (the frame-time tool) on the game's process for the
session, and charts FPS for the whole session but judges only the play
period. The run command writes the `fps` lines, frame-drop and stutter
issues and the summary through `run_agent`'s `on_end`. PresentMon sees only
frames presented through Direct3D and the like, so the stand-in game has
`--direct3d` for these tests.

### Recorder (F3.1)

Built (F3.1): `game_smoke_tester/recorder.py`. Records the game window
from the same capture as the agent (30 fps), scaled to fit 720p (B5), to an
H.264 MP4 through ffmpeg from `imageio-ffmpeg` (NVENC on the GPU, else
libx264). Fragmented, so a cut-short video plays; video time is wall time
from `Recorder.started`, which is also the run log's zero. The run log is built (F1.4,
`game_smoke_tester/run_log.py`): JSON lines (a meta line, then step and
issue lines, then a result line with the calls, spend and end time), each flushed as
it's written, with the API key redacted.

### Report builder (F3.2, F3.3)

Built (F3.2): `game_smoke_tester/report.py`. Reads the run folder, works
out each game's verdict (Pass, Warning, Fail, Inconclusive, with the
reason), and writes one self-contained `report.html`: for each game its
facts, its video with the agent's steps beside it (highlighted as it
plays, click to jump), the issues (click to jump) and an FPS chart with a
data table; "not recorded" with the reason for anything missing. Built at
the end of every run, or rebuilt with `python -m game_smoke_tester.report
<run folder>`. Works offline; everything from the run log is escaped.
Built (F3.3): a results table at the top, a row per game linking to its
section (verdict, time to gameplay, FPS, 1% low, issue count, cost; the
reason instead of numbers for a game that was skipped or didn't launch),
and the run's duration and total cost.

### Control panel (F5.1)

Built (F5.1, `docs/design/F5.1.md`): `game_smoke_tester/panel.py` and
`panel_data.py`. `python -m game_smoke_tester.panel` serves one page
(`panel_page/index.html`) from FastAPI under uvicorn, bound to `127.0.0.1`
only (port 8765 unless `--port`). The page reads `/api/games` (each game in
`games.toml` with its newest finished result) and `/api/runs` (the run
folders, newest first, each with its report link). `/runs/...` serves the
run folders, so reports open with their videos. `panel_data.py` reads the
config and the run folders, with no web code. Verdicts come from
`report.read_games()`, so the panel and the report agree.
Built (F5.2): `panel_run.py` starts the run command as its own process for
the games picked on the page (`--game`, `--play-min 1` for a demo run,
`--stop-file`, `--runs-dir`), keeps what it knows in `runs/.panel-run.json`,
and stops a run by creating its stop file. The run command then ends as on
Ctrl+C. The launcher brings the game's window to the front once found
(`bring_to_front`, S5.2.2); when Windows won't allow it, the run log gets a
note to click the game. `POST /api/run`, `POST /api/run/stop` and
`GET /api/run/live`; every
request's Host, and every `POST`'s Origin, must be the panel's own.

**Built (F5.3):** the live feed. `GET /api/run/live?after=N` adds the run's
entries from line N on (`panel_data.live_feed`): the lines of all its game
run logs, numbered in game order, each worded as the report words it (time,
screen type, action, reason, cost, screenshot link, problems). Only whole
lines are read; a half-written last line waits for the next poll. At most
the latest 200 entries come back, with a count of the earlier ones. The
page polls once a second, adds the new entries at the top with
`textContent` only, and keeps at most 200. The agent writes a `call` line
just before each model call, and the step line keeps the reply as received
(`reply`, at most 4,000 characters; none after a failed call). While a
call line has no step after it, the feed's `calling_for_s` counts from the
log's last change, and the page shows "Asking the model… N s"; each step
shows its reply under "Model's reply".

## Interfaces

Exact shapes are set in each feature's design and copied here once the
feature is done.

- **Config → Run command:** `games.toml` (TOML), read by
  `config.load_config(path) -> RunConfig`; each game is a `GameConfig`
  (`name`, `app_id` or `command`, `process`, `play_time_min`,
  `menu_timeout_min`). Format and rules: `docs/design/F1.2.md`,
  `games.example.toml`.
- **Run folder:** `runs/<YYYYMMDD-HHMMSS>/` holds `tester.log`, (F3.2)
  `report.html`, and `<n>-<game-slug>/` per game with `run_log.jsonl`,
  `step_NNNN.jpg` screenshots and (F3.1) `video.mp4`. Outcomes the run
  command adds: `didn't launch: <reason>`, `stopped by user`, `tester
  error` (with `error`).
- **Run command → Launcher:** `launch(game, timeout_s=120) -> LaunchedGame`
  (`name`, `pid`, `hwnd`, `started_at`) or `LaunchError`;
  `close(launched, timeout_s=15) -> CloseResult` (`forced`,
  `already_exited`).
- **Agent loop → Controller:** `Controller.perform(Action)`, where
  `Action(kind, button, stick, direction, duration_s)` has kind `press`,
  `hold`, `stick` or `wait`; a bad action raises `ActionError` before
  anything is pressed. The run holds `with Controller() as pad:` for the
  whole run; `ControllerError` if it can't plug in. Names and rules:
  `docs/design/F1.3.md`.
- **Agent loop ↔ Vision model:** `Decider.decide(screenshot, goal, recent,
  hint=None, stuck=None) -> Decision(action, reason, screen_type, cost_usd,
  problem, note, target)`; 3 failed calls in a row, or the run's 4th 503
  (counted in `Budget`), raise `AgentError`.
  Model, prompt and reply schema: `docs/design/F1.4.md`; hint, target and
  stuck notice: `docs/design/F1.7.md`.
- **Run command → Agent loop:** `run_agent(game, capture, controller,
  budget, run_log, stop, decider) -> AgentResult(outcome,
  reached_gameplay_after_s, played_s)`; it writes the step lines and the
  game's result line.
- **Run log → Report builder:** the run log's lines (F1.4), plus the `fps`
  lines, FPS summary and issue kinds fixed in `docs/design/F3.2.md` for the
  watchdogs (F2.1) and frame times (F2.2) to write.

## Key decisions

| Area | Chosen | Main alternative rejected | Trade-off accepted | Decision |
|---|---|---|---|---|
| Approach | New black-box project, games run on this PC | Extend `game-ai-harness` with a black-box adapter | No game state, no reproducible runs; rebuilds recording and reporting | [2026-11-23 - Start fresh instead of extending game-ai-harness](decisions.md#2026-11-23---start-fresh-instead-of-extending-game-ai-harness) |
| Virtual controller | ViGEmBus 1.22.0 driven with `vgamepad` (proven by S1.1.1) | VIIPER with usbip-win2 | A retired kernel driver with no future fixes | [2026-11-23 - Virtual Xbox controller](decisions.md#2026-11-23---virtual-xbox-controller-vigembus-driven-from-python-with-vgamepad), [2026-11-24 - spike result](decisions.md#2026-11-24---controller-spike-result-keep-vigembus-and-vgamepad) |
| Report | One self-contained HTML file written by Python; run-log formats for F2.1/F2.2 fixed in advance | Jinja2; a chart library; building F2.1/F2.2 first | HTML in Python strings | [2026-11-24 - Report](decisions.md#2026-11-24---report-one-html-file-written-by-python-run-log-formats-fixed-now-built-every-run) |
| Watchdogs | Any exit before the session ends is a crash; hangs by our own `WM_NULL` ping (unanswered for 5 s), given 30 s to recover | Exit code 0 as a clean exit; `IsHungAppWindow` (wrong for South of Midnight, B6); stopping at once on a hang | A clean quit is a Fail; a little message traffic to the game's window; a game hung for good runs 35 s more | [2026-11-25 - Hangs by our own ping](decisions.md#2026-11-25---hangs-by-our-own-ping-still-30-s-to-recover), [2026-11-25 - Crashes](decisions.md#2026-11-25---crashes-any-exit-before-the-session-ends) |
| Frame times | PresentMon console 2.6.0.0 from winget; the owner in Performance Log Users; chart the session, judge the play period | Frame arrivals from the window capture; reading the events in Python; running the tester as admin | An outside program and a group membership on the PC | [2026-11-25 - Frame times](decisions.md#2026-11-25---frame-times-presentmon-console-from-winget-with-performance-log-users), [2026-11-25 - FPS numbers](decisions.md#2026-11-25---fps-numbers-chart-the-session-judge-the-play-period) |
| Video | H.264 MP4, 30 fps up to 720p (B5; was 1080p), from the window capture, ffmpeg from `imageio-ffmpeg` | ffmpeg's own `ddagrab`; winget-installed ffmpeg | CPU per frame in the tester; NVENC depends on the bundled build | [2026-11-24 - Video](decisions.md#2026-11-24---video-h264-mp4-at-30-fps-up-to-1080p-from-the-window-capture-through-imageio-ffmpeg) |
| Vision model | Gemini 4 Hydrogen through `google-genai` (prepaid); was Gemini 3.8 Flash | Gemini 3.8 Flash, 3.5 Flash-Lite, Nano Banana 2.1 (S1.8.1's comparison); Claude Haiku / Sonnet 5.5 | A Claude-built tool runs on Gemini; faster replies mean more calls a game | [2026-11-30 - Vision model: Gemini 4 Hydrogen](decisions.md#2026-11-30---vision-model-gemini-4-hydrogen) (was [2026-11-24](decisions.md#2026-11-24---vision-model-gemini-38-flash-through-google-genai)) |
| Stack | Python 3.14 with uv; `windows-capture` for the game window | C# / .NET 9; `mss` or `dxcam` for capture | Windows APIs through packages and `ctypes`; the least-used capture library | [2026-11-24 - Language and stack](decisions.md#2026-11-24---language-and-stack-python-314-with-uv-windows-capture-for-screen-capture) |
