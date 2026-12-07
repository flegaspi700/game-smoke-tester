# Manual tests

Checks only a person can judge: how something looks, feels or plays.
Write the steps once per feature, then record a result each run. Rules: the
standard's `testing.md` → Manual tests.

---

## F1.1 — Controller spike

**What to check:** a virtual Xbox controller plugged in by a script drives
an installed PC Game Pass game's menus, and is gone when the script ends.

**Steps:**
1. Install `vgamepad==0.2.0` in a venv with
   `VGAMEPAD_SKIP_VIGEMBUS_INSTALL=true`. Activate it, or set `SPIKE_PYTHON`
   to its `python.exe` (`spikes/S1.1.1-controller/run.sh` uses that).
2. Run `bash spikes/S1.1.1-controller/run.sh check`: every line should say
   PASS.
3. Put the game at its title screen. Run
   `bash spikes/S1.1.1-controller/run.sh menu`, and within the 10 s
   countdown focus the game (or leave the terminal focused, to test
   without focus).
4. You should see: A leaves the title screen; the stick and D-pad move the
   highlight on the next screen; B goes back.
5. Run `menu` again and press Ctrl+C during the countdown, then open
   `joy.cpl`: "Controller (XBOX 360 For Windows)" should not be listed.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-24 | a96de44 + uncommitted spike fixes | Pass | `check`: pad visible to XInput (user index 0), A and left stick read back, all released, pad unplugged. The first plug-in on this PC failed with `VIGEM_ERROR_TARGET_NOT_PLUGGED_IN` while Windows set up its Xbox 360 driver (`xusb22`) for the first time; worked on retry. |
| 2026-11-24 | a96de44 + uncommitted spike fixes | Pass | S1.1.1 AC1, **South of Midnight**, game focused. A: title screen → difficulty screen. Stick left/right and D-pad left/right change the difficulty; up/down do nothing on that screen (it's a left/right selector). B: back to title. After the script unplugs the pad, the game shows "reconnect game controller". |
| 2026-11-24 | a96de44 + uncommitted spike fixes | Pass | S1.1.1 AC2, **South of Midnight**, terminal focused: the game reacted the same way, so it doesn't need focus. "Reconnect game controller" again on unplug. |
| 2026-11-24 | a96de44 + uncommitted spike fixes | Pass | S1.1.1 AC3, Ctrl+C during the countdown: no spike process left, no virtual Xbox 360 device present. `joy.cpl` first still listed "Controller (XBOX 360 For Windows)", gone when reopened. ("XBOX Synthetic Gamepad Bus" is the Xbox app's own device, present since boot.) |

---

## F1.2 — Launch and close games

**What to check:** S1.2.2 AC2: launched from its config, the real game's
own window is found, not a launcher's or a splash screen's. And it closes
cleanly.

**Steps:**
1. Make sure the game isn't running. Use `games.example.toml`, or a copy
   whose first game is the one to check.
2. Run `uv run python -m game_smoke_tester.launcher games.example.toml`
   and leave the game alone while it starts.
3. When it prints `Process:` and `Window:`, you should see: the process is
   the game's own exe (for South of Midnight, `SouthOfMidnight.exe`, not
   `GameLaunchHelper.exe`); the window title and size are the game's main
   window, which is on screen; no splash or launcher window is named.
4. Press Enter. The game should close by itself (`forced=False`) and no
   longer be in Task Manager.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-24 | 51a84fe | Pass | S1.2.2 AC2, **South of Midnight**, launched by app ID from `games.example.toml` without the Xbox app open. Found `SouthOfMidnight.exe` (not `GameLaunchHelper.exe`), window "SouthOfMidnight", 1707 x 1067: the game's main window, no splash or launcher picked. Enter: closed by itself (`forced=False`), gone from Task Manager. The size is in scaled units (probably 2560 x 1600 at 150%): the tester isn't DPI-aware, which screen capture (F1.4) must allow for. |

---

## F1.3 — Virtual controller

**What to check:** S1.3.2 AC2: stopped with Ctrl+C, the virtual controller
is gone from Windows' Game Controllers list within 2 s. Also (not a
criterion): ending the process outright still removes the pad.

**Steps:**
1. Close any games. Open `joy.cpl` (Win+R, `joy.cpl`) and leave it open.
2. Run `uv run python -m game_smoke_tester.controller demo`. Within a few
   seconds `joy.cpl` should list "Controller (XBOX 360 For Windows)".
3. Press Ctrl+C. The demo prints the time it unplugged. Within 2 s,
   `joy.cpl` should no longer list the controller (close and reopen it if
   it doesn't refresh).
4. Run the demo again, then end its `python.exe` from Task Manager
   (Details tab, the one using the most CPU, or the newest). `joy.cpl`
   should drop the controller too.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-24 | bb985e8 | Pass | S1.3.2 AC2: `joy.cpl` empty before; "Controller (XBOX 360 For Windows)" listed while the demo ran; gone almost instantly after Ctrl+C (well within 2 s). Step 4 (ending the process from Task Manager) not run. |

---

## F1.4 — Vision agent

**What to check:** F1.4 Done when: from South of Midnight's title screen,
the agent reaches gameplay within 5 minutes, plays for 3, and every
decision (screenshot, action, reason) is in the run log. Also S1.4.2 AC4
(the real model on a saved title screen). Both cost money (prepaid Gemini).

**Steps:**
1. Close games, and make sure South of Midnight isn't running.
   `GEMINI_API_KEY` must be in `.env`.
2. Run `uv run --env-file .env python -m game_smoke_tester.agent games.example.toml`
   and leave the PC alone. It plugs in the controller, launches the game,
   and runs the agent (at most about 8 minutes; about $0.40 now).
3. You should see the agent get through the title and menus into the game,
   then move around and interact for about 3 minutes; then the game closes
   and it prints the outcome, the model calls and the spend.
4. In the printed run folder, `run_log.jsonl` should have a meta line, a
   step line per screenshot (`step_0001.jpg` ...) with an action and a
   reason, and a result line with outcome `played`.
5. For S1.4.2 AC4: copy that run's title-screen screenshot (usually
   `step_0001.jpg`) to `tests/data/local/title_screen.jpg` (git-ignored),
   then run `uv run --env-file .env pytest -m costs_money`.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-24 | a37f437 | Pass | F1.4 Done when, **South of Midnight**, run by the agent (Claude ran the command; owner watching). Outcome `played`: gameplay reached after 139 s (limit 5 min), played 185 s. 57 steps, 57 screenshots, a reason for each, no safe defaults needed. Skipped the intro (held B at "(B) to skip"), New Game, default difficulty, closed a tutorial popup; in play mostly moved (22 left-stick) and looked around (6 right-stick) with a few X/Y/RB presses. About 5.7 s a step. 57 calls, $0.187 at the cap's 2027 prices (about half at today's). Run folder `runs/20261124-145015-south-of-midnight/`. Owner's observations: skippable screens were skipped, but slowly (the intro's hold-to-skip took several tries; a 3-page tutorial popup took 9 steps, about 45 s). In play, only the first interaction worked (it guessed A, X, then Y before reading "Y Inspect"); after that it explored rooms at random and never followed the game's objective indicators. Follow-up: S1.4.6. Note: screenshots show the owner's Xbox gamertag; they stay local but are sent to Google with each call. |
| 2026-11-24 | a37f437 | Pass | S1.4.2 AC4: `step_0004.jpg` (title screen and main menu) saved as `tests/data/local/title_screen.jpg`; `uv run --env-file .env pytest -m costs_money`: 1 passed in 4.09 s. Confirms gemini-3.8-flash accepts image input. |

### S1.4.6 AC3 — The agent plays with purpose

**What to check:** from South of Midnight's title screen, the agent reaches
gameplay and plays for 3 minutes, heading for on-screen objectives and
prompts rather than wandering. The run log shows it doing so more than
once, and the owner judges the play purposeful. Record the cost per game.
One real run, about $0.15 (thinking stays low).

**Steps:**
1. Close games. Run `uv run --env-file .env python -m game_smoke_tester games.toml`
   and leave the PC alone.
2. Open `runs/<time>/report.html` and watch the video beside the steps.
3. In the steps (or `run_log.jsonl`), find reasons that name an objective
   marker, waypoint or button prompt, and the notes the model kept
   (`"note"` in step lines). More than one step should head for an
   objective or press a prompted button.
4. Judge the play: does it follow the game's lead, or wander? Note the
   spend from the console's last line.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-25 | S1.4.6 branch, uncommitted | Partial | **South of Midnight** (`runs/20261125-135155/`, $0.177, 53 calls, played: gameplay after 45 s, 183 s of play). 9 of 42 play steps named an objective marker or prompt: it walked to an interaction marker on a picture frame, pressed Y on a "Y Inspect" prompt (a dialogue with a doll) and B on "B Back", and headed for a kitchen marker near the end. Notes kept: "B = skip cutscene", "Y = Inspect", "B = Back from inspect view". It also tried A, X and Y on a marker with no prompt, and spent long stretches turning the camera and walking room to room. Owner: navigation a bit faster, but it didn't reach all the markers; not purposeful. AC3 narrowed to what passed (heading for prompts and pressing them); the purposeful-play judgement moved to S1.4.7 (Phase 2), to be brainstormed. |

---

## F1.5 — One-game run command

**What to check:** F1.5 Done when: one command with a one-game config runs
launch, agent, play and close on South of Midnight, and leaves a run folder
with the run log and screenshots. Also a real Ctrl+C from the keyboard.
Costs money (about $0.10-0.20 a full run).

**Steps:**
1. Close games. Copy `games.example.toml` to `games.toml` (git-ignored).
2. Run `uv run --env-file .env python -m game_smoke_tester games.toml` and
   leave the PC alone. The console shows progress (run folder, launching,
   agent playing, closing, outcome, model calls and spend); exit code 0.
3. Check `runs/<time>/`: `tester.log`, and `1-south-of-midnight/` with
   `run_log.jsonl` (meta, steps, result) and the screenshots.
4. Ctrl+C: run it again and press Ctrl+C in the console once the agent is
   playing. The game should close, the console say it stopped, the exit
   code be 130, and the run log end with "stopped by user". (`joy.cpl`
   shows no virtual controller afterwards.)

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-24 | d3c78be | Pass | F1.5 Done when, **South of Midnight**: `uv run --env-file .env python -m game_smoke_tester games.toml` (run by Claude in the background, owner watching). Exit 0, outcome `played`: gameplay after 48 s (Continue from the earlier save), played 180 s; `runs/20261124-152605/` with `tester.log` and `1-south-of-midnight/` (run log: meta, 33 steps with no problems, result; 33 screenshots). 33 calls, $0.107 at the cap's prices. Closing took exactly 15 s: the game ignores the close request mid-game and was ended (a warning is now logged when that happens). |
| 2026-11-24 | d3c78be | Not run | Ctrl+C step: pressed Ctrl+C on a `!` command in Claude Code, which ended the tester outright instead of delivering Ctrl+C, so no cleanup ran: no result line, South of Midnight left running (closed afterwards, forced). The virtual pad was gone anyway: ViGEmBus drops it when the process dies. To repeat from a real terminal (PowerShell). The killed-outright gap is S1.5.3. |
| 2026-11-24 | cc86ee7 | Pass | Ctrl+C step, from a real PowerShell terminal (owner): Ctrl+C 13 s into play; "Ctrl+C: stopping", the game ignored the close request and was ended after 15 s (warning logged), "Stopped with Ctrl+C: game closed, controller unplugged". Run log ends with `stopped by user` (2 calls, $0.006); no game process left, no XInput controller left. |

### S1.5.3 AC2 — The game closes when the tester is killed

**What to check:** with South of Midnight launched by the run command,
ending the tester from Task Manager closes the game within 5 s (and
PresentMon with it). Free with the fake model; a real run works too.

**Steps:**
1. Close games. In PowerShell from the repo root:
   `$env:PYTHONPATH = "."; uv run python spikes/B5-video-lag/run_fake.py`
   (the run command with the tests' fake model: no model calls).
2. Once the console says "Agent playing", open Task Manager → Details,
   find the `python.exe` whose command line runs `run_fake.py` and whose
   parent is the other `python.exe` (add the Command line column), and
   End task.
3. Within 5 s, `SouthOfMidnight.exe` and `presentmon.exe` are gone from
   Details. (Intel's `PresentMonService` stays: it isn't the tester's.)
   `spikes/S1.5.3-kill-on-close/kill_run.py` does steps 1-3 by itself,
   killing the tester the way End task does.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-25 | S1.5.3 branch, uncommitted | Pass (scripted) | Accepted by the owner in place of a Task Manager run (the script kills the process the same way End task does). `kill_run.py` (Claude): the tester's `python.exe` killed outright 10 s into play; 5 s later no `SouthOfMidnight.exe`, `presentmon.exe` or ffmpeg left; only the PresentMon trace session (cleared by the next run). Before PresentMon's job was added, the same check left `presentmon.exe` running. |

---

## F1.6 — Multi-game runs

### S1.6.4 — The Phase 2 games are configured

**What to check:** each Phase 2 game in `games.toml` starts and closes
through the launcher, and its captured frame is clean (S1.6.4 AC1); the
example config lists them (AC2). No model calls.

**Steps:**
1. Launch each game once by hand first: first-run prompts done, a save to
   continue from where it helps, and on the main monitor (Indiana Jones
   first opened on the second monitor; moving it once fixed that).
2. Run `$env:PYTHONPATH = "."; uv run python spikes/S1.6.4-games/launch_each.py`
   and leave the PC alone. Each game: window found, frame saved to
   `runs/s164/<game>.png`, closed, nothing left running.
3. Look at the frames: content only, no window border, nothing cut off.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-25 | S1.6.4 branch, uncommitted | Pass | All five launched and closed, nothing left running; windows 1707 x 1067 at (0, 0) on the main monitor. Window after: South of Midnight 10.1 s, Silksong 8.3 s, Hi-Fi RUSH 10.8 s, Vampire Survivors 9.3 s, Indiana Jones 12.3 s. South of Midnight and Vampire Survivors ignored the close request and were ended after 15 s; the others closed when asked. Frames clean (logos, an autosave notice, a photosensitivity warning). Every game shows the NVIDIA app's "Press Alt+Z" overlay notice at start, drawn into the game's picture; it can be turned off in the NVIDIA app. AC2: `games.example.toml` lists the five games' `app_id` and `process`; `test_example_config_loads` checks them. |

### F1.6 Done when — five games in one run

**What to check:** one command runs the five Phase 2 games one after
another with nobody touching the PC; each game has its own result; a
problem in one game doesn't stop the others; games 2-5 still respond to
the virtual controller (B9). About $1 and 25-30 minutes.

**Steps:**
1. Each game closed, `games.toml` copied from `games.example.toml`
   (cost cap $2).
2. Run `uv run --env-file .env python -m game_smoke_tester games.toml` and
   leave the PC alone until it prints the report path.
3. Check the result line and run log of each game, that its menu steps
   went through on controller presses, and that nothing is left running.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-26 | 2b0bd50 | Pass (on games 2-5) | Not untouched throughout: at the start of game 1 the owner may have pressed Enter while working in another window, and clicked the South of Midnight window. Games 2-5 (four games, from 10:25) ran with nobody touching the PC, which meets the 3-to-5-game check; South of Midnight's results may have been affected by the input (it pressed A twice at Continue before the game loaded). Why the window needed a click is not known yet (the S1.1.1 spike found focus wasn't needed). `runs/20261126-102003/`, 22 min 49 s, 235 model calls, $0.784 of the $2 cap. All five "played" (gameplay reached, about 182 s of play each), each with its own folder, result line, video and report section. Per game (gameplay after / calls / cost / verdict): South of Midnight 69 s / 38 / $0.122 / Pass; Silksong 36 s / 44 / $0.146 / Pass; Hi-Fi RUSH 100 s / 45 / $0.148 / Warning (1 stutter); Vampire Survivors 52 s / 58 / $0.199 / Pass; Indiana Jones 48 s / 50 / $0.168 / Warning (frame drop to 22 fps for the whole session, average 24.7 fps, 130 stutters listed). Problems that didn't stop the run: a model call failed with 504 DEADLINE_EXCEEDED in South of Midnight (the agent carried on), its video fell up to 41.6 s behind (B5), and South of Midnight and Vampire Survivors ignored the close request and were ended after 15 s. B9 not seen: in games 2-5 the menus, save slots and level-up picks advanced on the agent's presses. No leftovers noted between games; nothing left running after (only the PresentMon service). Seen along the way: South of Midnight's verdict says "no issues" while its video-lag issue is listed (B8, again); Indiana Jones's issue list has 130 stutter lines; in Silksong the agent spent about a minute pushing against the right wall before turning back (F1.7's subject). |

---

## F1.8 — Choose the vision model

### S1.8.1 — Compare models on saved frames

**What to check:** S1.8.1 AC1-AC3: the same 20 frames from the Phase 2 exit
runs, each with what the agent had at that step (goal, current play hint,
notes, target, last 5 steps), sent to `gemini-3.8-flash`,
`gemini-3.5-flash-lite` and `gemini-4-hydrogen`. Compare the replies, how
long each took, failures and cost; the owner picks one. About $0.20.

**Steps:**
1. Run `$env:PYTHONPATH = "."; uv run --env-file .env python spikes/S1.8.1-model-compare/compare.py`.
2. Read `runs/s181/compare.md`: the summary per model (usable replies,
   timeouts, other failures, median and slowest time, cost per game at
   2027 prices), then the replies side by side with what the run did.
3. Judge, frame by frame, which model's reply is better: especially
   Silksong's cage, Vampire Survivors' crowd and Game Over screen, and
   Indiana Jones facing walls.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-30 | aba3368 + S1.8.1 script | Pass | `runs/s181/compare.md`: 60 calls, $0.212 at 2027 prices, no failures or timeouts. Medians: 3.8 Flash 8.3 s (slowest 27.5 s), 3.5 Flash-Lite 1.1 s, 4 Hydrogen 2.8 s; per game at 33 calls (2027 prices): $0.13, $0.03, $0.19. All three handled menus, the level-up and Game Over screens, the "Y Inspect" prompt and turning from Indiana Jones' wall. Flash-Lite was weakest when stuck (Hi-Fi RUSH's railing twice, Indiana Jones' open passage, Silksong's wall). Hydrogen was consistent on Silksong (away from the cage and dead-end wall) and best at the railing, but chose "New Game" at South of Midnight's menu once. Also tried: `gemini-nano-banana-2.1` (`compare-gemini-nano-banana-2.1.md`), an image model: 20 of 20 refused the LOW thinking level ($0, counted as failures, AC3); probes with other settings returned an image, not text (about $0.05). Owner's choice: `gemini-4-hydrogen` (decision 2026-11-30). One reply per frame; replies vary. |

### S1.8.2 — Use the chosen model (F1.8 Done when)

**What to check:** S1.8.2 AC2 and F1.8's Done when: a real run on
`gemini-4-hydrogen` reaches gameplay, at the expected cost per call, and
(after AC3) picks Continue at the main menu. About $0.40, 5 minutes hands
off.

**Steps:**
1. A config with South of Midnight only, with its hint. Leave the PC alone.
2. Run `uv run --env-file .env python -m game_smoke_tester <that config>`.
3. From the run log: the main-menu steps, gameplay reached, calls, cost
   per call and per game, failed calls.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-30 | S1.8.2 branch, before AC3 | Fail | `runs/20261130-170020/`: played, gameplay after 94.8 s, 75 calls, $0.408 ($0.0054 a call, a step every 3.5 s), no failed calls, two objective prompts used. But at the main menu it chose **New Game** (dpad down, A, default difficulty), following the instructions' old "start a new game" (3.8 Flash had ignored it), and played the new game's intro and tutorial pop-ups. Led to S1.8.2 AC3 and the $3 cap (owner). |
| 2026-11-30 | S1.8.2 branch, with AC3 | Pass | `runs/20261130-172127/`: main menu "Continue highlighted, pressing A to select Continue"; gameplay after 41.1 s, played 183 s, 61 calls, $0.327 ($0.0054 a call, a step every 3.7 s), no failed calls; two objectives' prompts used (Y at 68 and 119 s); five flagged video-lag stretches (B5). F1.8 Done when met: comparison recorded, choice logged, a real run on the chosen model. |

## F1.10 — Combined actions and move plans

### S1.10.4 — Try it on Silksong (F1.10 Done when)

**What to check:** S1.10.4 AC1: saved Silksong frames where Hornet faced
a ledge or wall she couldn't get past, replayed with the new instructions
(about $0.06); the owner judges whether combined actions and plans are
used sensibly. AC2 and F1.10's Done when: in a real Silksong run, the video
shows Hornet getting onto a ledge or past an obstacle with a combined
action or a plan (about $0.40, 5 minutes hands off).

**Steps:**
1. Run `$env:PYTHONPATH = "."; uv run --env-file .env python spikes/S1.10.4-replay/replay.py`
   and read `runs/s1104/replay.md`.
2. A config with Silksong only, with its hint. Run
   `uv run --env-file .env python -m game_smoke_tester <that config>` and
   leave the PC alone.
3. In the run log, the steps with a `move` action or a `then`; in the
   report, watch the video at those times and the step text beside it.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-30 | ee085c9 | Fail | Replay 1, 9 frames on `gemini-4-hydrogen`: 8 of 9 replies were a `move` without `button` and `duration_s` (one raw reply: `{"kind": "move", "stick": "left", "direction": "left", "button_hold_s": 0.5}`), so unusable. $0.059 (plus one $0.007 probe). |
| 2026-11-30 | F1.10 branch | Fail | Replay 2, after the instructions said a move always needs all four fields and showed a whole move: the same, 8 of 9 unusable. $0.061. The reply schema, requiring only `kind`, was what shaped the replies. |
| 2026-11-30 | F1.10 branch | Pass | Replay 3, with the reply schema giving each kind its own shape, needed fields required (`runs/s1104/replay.md`): 9 of 9 usable; 8 jumped while moving toward the ledge ("left stick left + a held 0.5-0.8 s"), where the runs had jumped in place ("hold a") or pressed; the one at a dead-end wall walked away. No plans used on these frames. $0.078. Owner: go ahead with the real run (AC1). |
| 2026-11-30 | F1.10 branch | Pass | Real run, `runs/20261130-180552/`: gameplay after 33.9 s, played 181 s, 47 calls, $0.403, no failed calls, no issues, verdict Pass. 11 combined moves and 3 plans (an attack plan; a running jump, backing up then jumping left; "jump straight up, then steer left"). At 50 s a move (left, A held 0.8 s) got Hornet up onto the upper left ledge, into a part of the cave no earlier run reached (screenshots 13-14); at 174 s the jump-then-steer plan landed her on the mossy ledge (step 41: "Hornet is on the mossy ledge"). Several held jumps at the second ledge and the right wall fell short, then it went the other way, as the hint says. Owner: the video shows it (F1.10 Done when). |

---

## F1.7 — Reach the game's objectives

### S1.7.2 — Offline replay check

**What to check:** whether a per-game hint changes what the model does at
an objective marker, before building the rest of F1.7. Saved frames from a
real run are sent to the real model with and without the hint, each with
the agent's previous 5 steps and its notes at that point. About $0.05.

**Steps:**
1. Run `$env:PYTHONPATH = "."; uv run --env-file .env python spikes/S1.7.2-replay/replay.py`.
2. Read the replies side by side (printed, and in `runs/s172/replay.md`):
   at a marker with no prompt showing, does the hinted version keep
   approaching instead of pressing buttons, and still press the button
   once a prompt shows?

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-25 | S1.7.2 branch, uncommitted | Pass | South of Midnight, frames from `runs/20261125-135155/`, hint: "Objectives show as a white circle. Walk to one until a button prompt (such as Y) appears, then press that button. Don't press buttons at a circle until a prompt shows." 12 calls, $0.042. At the picture-frame circle with no prompt (steps 15-18), the model without the hint pressed X, X and Y in 3 of 4 frames (as the run did); with the hint it moved closer every time, once quoting it. With the "Y Inspect" prompt showing (step 26), both pressed Y. At the kitchen circle from a distance (step 52), both walked toward it. Owner: pass; the hint makes it approach until a prompt shows. Not shown: whether approaching brings the prompt up (the run's frames 16-18 already looked close), which is what the target and stuck rule (S1.7.3, S1.7.4) and S1.7.5's real run cover. One pass per frame; replies vary between calls. |

### S1.7.5 — Reach objectives on South of Midnight (F1.7 Done when)

**What to check:** S1.7.5 AC1: from the title screen, with its hint, the
kept target and the stuck rule, the agent reaches objective markers it sees
and uses their prompts more than once in 3 minutes of play, and the owner
judges the play purposeful. About $0.20 and 6 minutes, hands off.

**Steps:**
1. A config with South of Midnight only and its `play_hint` (copied from
   `games.example.toml`). Close or minimise other windows.
2. Run `uv run --env-file .env python -m game_smoke_tester <that config>`
   and leave the PC alone.
3. Read the run log's targets, prompts pressed and `"stuck"` steps, and
   watch the report's video.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-26 | 8370bb5 | Fail | `runs/20261126-114657/`, nobody touched the PC. Gameplay after 54 s, 181 s of play, 52 calls, $0.191. First marker reached and used: at 62 s it named the white circle on the kitchen wall as its target and kept it for 77 s, walking up and adjusting with no buttons pressed at the circle (the hint held), until "Y Inspect" showed at 139 s; it pressed Y, inspected, pressed B to leave. Second marker not reached: from 163 s to the end (about 70 s) its target changed about 8 times (sofa, picture frame, "the left", wall frame, counter box, table, counter) with several circles on screen, and the camera swung left and right. No stuck notice (the 3D camera kept the screen changing, a risk the design named). One marker's prompt used, not more than once: owner's verdict Fail. Video lag 3 times, up to 6.8 s (B5). |
| 2026-11-26 | 85e9b31 | Pass | `runs/20261126-121719/`, nobody touched the PC. After the first run: South of Midnight's hint got the owner's rules (pick the circle seen first, then the nearest, then the leftmost; get really close) and a target is kept until it's reached or abandoned (S1.7.3 AC6). Gameplay after 48 s, 188 s of play, 48 calls, $0.176. Two markers reached and used: the kitchen-wall circle targeted at 59 s, "Y Inspect" at 84 s (25 s, against 77 s in the first run), pressed Y, inspected, B to leave; then the framed picture across the room targeted at 125 s and held for 78 s, around the counter and a chair, with no switching, "Y Inspect" at 203 s, Y, inspected, B, heading for the next room at 227 s. Each time it pressed Y once more while the prompt still showed (harmless). No stuck notices (it wasn't stuck). Owner: pass for now, an improvement. Video lag twice, up to 8.7 s (B5). |

### S1.7.6 AC2 — Walk around obstacles (replay)

**What to check:** whether the "walk around what blocks your way" guidance
changes what the model does when Hazel faces the kitchen counter, and
whether it still stays put at circles above the counter. Saved frames are
sent to the real model with and without the guidance. About $0.05, no game
needed.

**Steps:**
1. Run `$env:PYTHONPATH = "."; uv run --env-file .env python spikes/S1.7.6-replay/replay.py`.
2. Read the replies side by side (printed, and in `runs/s176/replay.md`):
   with the guidance, does it go around the counter (second run's steps
   29-31) while staying at circles above the counter (first run's steps 20
   and 24)?

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-30 | 325239a | Pass (weak) | 12 calls, $0.046. Frames from `runs/20261126-121719/` (steps 27, 29, 30, 31) and `runs/20261126-114657/` (steps 20, 24). No harm: at the circles above the counter (20, 24) both versions stay at the counter, and the open-floor control (27) goes up_left either way. Little gain: in front of the counter (31) both versions already go left around it; with the counter in the way and open floor to the left (30) both still push up into it; the only change is step 29 (up without, up_right with, which is what the run did). The model's reasons name the counter more often with the guidance. Owner: pass, but the guidance is weak and may need rewording (for example, step sideways when the last move barely changed the screen and something is in front) if bumping into obstacles shows up in later runs. One pass per frame; replies vary between calls. |

---

## F3.2 — Run report

**What to check:** F3.2 Done when, S3.2.2 AC2, S3.2.3 AC1 and AC3, and the
accessibility pass (NFR5, `docs/accessibility.md`). Uses a real run of
South of Midnight (about $0.10) and the sample run (issues and FPS chart,
which real runs don't have until F2.1 and F2.2).

**Steps:**
1. Real run: `uv run --env-file .env python -m game_smoke_tester games.toml`.
   Open `runs/<time>/report.html` by double-click (offline). It should show
   the game, its verdict and reason, the facts, the video with the agent's
   steps beside it, "No issues found." and "FPS not recorded" with a reason.
   Play the video: the highlighted step should follow it, and the list keep
   it in view. Click a few steps: the video jumps to each. Check what the
   steps and verdict claim against the video.
2. Sample run: copy `tests/data/sample_run` to `runs/sample-report`, run
   `uv run python -m game_smoke_tester.report runs/sample-report`, open its
   `report.html`. Click each issue: the video jumps to its time. The FPS
   chart and its table show 2 seconds with a dip below the dashed 30 FPS line.
3. A report with 500 steps (S3.2.3 AC3) opens and is usable (scrolls, plays)
   within 3 s.
4. Accessibility: keyboard only (Tab through steps and issues, Enter/Space
   to jump, video controls), focus always visible; browser zoom 200%;
   a quick Narrator pass over the headings, verdict and a step.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-24 | fed57fd | Pass | F3.2 Done when, real run on **South of Midnight** (`runs/20261124-171800/`, $0.128, played: gameplay after 71 s, 183 s of play): `report.html` opened offline and showed the game, verdict, facts, "FPS not recorded" with the reason, and the video (254.9 s, 1728 x 1080, NVENC; matches the session) with the agent's steps beside it; the highlighted step followed the video, clicking steps jumped it, and the steps matched the video (owner). Finding: the video is 230 MB for 255 s at 8 Mbit/s, more than the design's estimate; to be lowered as a follow-up. |
| 2026-11-24 | fed57fd | Pass | Sample run (`runs/sample-report/`): S3.2.2 AC2, clicking "hang at 0:01 for 1.2 s" jumped the video to 0:01; the FPS chart dips below the dashed 30 FPS line (owner). The sample's verdict is Fail on purpose (it has a hang). |
| 2026-11-24 | fed57fd | Pass | S3.2.3 AC3: the 500-step report (`runs/sample-500-steps/`, 165 KB) opened and was usable within about 3 s (owner). |

---

## F3.3 — Results across games

### F3.3 Done when — the results table

**What to check:** F3.3 Done when: after a multi-game run, the report
opens on a results table with one row per game, each linking to that
game's section. Uses the F1.6 five-game run, rebuilt ($0, no game needed).

**Steps:**
1. Rebuild its report: `uv run python -m game_smoke_tester.report runs/20261126-102003`.
2. Open `runs/20261126-102003/report.html` by double-click.
3. Check the table is the first thing under the heading: one row per game
   (name, verdict, time to gameplay, average FPS, 1% low, issues, cost),
   and the whole run's duration and total cost below.
4. Click each game's name: the page jumps to that game's section. Also
   with the keyboard (Tab to the name, Enter), and in dark mode.
5. Check the numbers against each game's section, and the totals against
   `tester.log` ("Model calls: 235, spent $0.784"; 10:20:03 to 10:42:52).

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-30 | b709523 | Pass | `runs/20261126-102003/report.html` rebuilt: the table opens the report with a row per game (South of Midnight, Silksong, Hi-Fi RUSH, Vampire Survivors, Indiana Jones), duration 22:49 and total $0.784, matching `tester.log` (the old summary said $0.199, B10). Owner: the report worked. |

---

## F3.4 — Report refinements

### F3.4 Done when and S3.4.3 AC3 — the refinements on a real report

**What to check:** F3.4 Done when: on a real multi-game report, a
recovered hang shows as a Warning, stutters show their counts, and
clicking a second on the FPS chart (or pressing Enter on its table row)
jumps the video there. S3.4.3 AC3, with the accessibility checks (NFR5)
rechecked. Uses the F1.6 five-game run, rebuilt ($0, no game needed).
No saved run has a recovered hang yet (none of `runs/` has
`"recovered": true`): that part is covered by S3.4.1's unit tests until a
real run has one.

**Steps:**
1. Rebuild its report: `uv run python -m game_smoke_tester.report runs/20261126-102003`.
2. Open `runs/20261126-102003/report.html` by double-click.
3. Indiana Jones's issue list: stutters covering several frames read like
   "stutter at 2:21 (3 frames)"; single-frame ones have no count.
4. In a game's Frame rate section, click a dip on the chart: the video
   jumps to that second (give or take a second, and B5's lag).
5. Open "FPS per second (table)", Tab to a time and press Enter: the video
   jumps there.
6. Accessibility (`docs/accessibility.md`): keyboard only, visible focus
   on the table's buttons, zoom 200%, and Narrator reads each game's own
   chart description (B11).

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-30 | 0c37158 | Pass | `runs/20261126-102003/report.html` rebuilt (F1.6's five games). Owner checked the report following the steps above, including the accessibility recheck: good. Stutters with several frames read like "stutter at 0:48 (3 frames)"; each chart has its own ids (`fps-title-1` to `fps-title-5`). Recovered hang: no saved run has one, so it's covered by S3.4.1's unit tests only. |

---

## F2.2 — Frame rate and stutter

**What to check:** F2.2 Done when: for South of Midnight, the report shows
FPS over time, average FPS, 1% low and a stutter count for the play
period, and the average is within 10% of the Xbox Game Bar performance
overlay's for the same play. Needs PresentMon (`presentmon --help` runs)
and the owner in Performance Log Users (`whoami /groups`). One real run,
about $0.15.

The overlay keeps no session average: its FPS tab shows the current FPS
and "AVG FPS" over the last 60 seconds. So the check compares several
60-second windows of play, read from timed screenshots (the widget shows
up in screen captures).

**Steps:**
1. Open the Xbox Game Bar (Win+G), choose Performance, open its **FPS**
   tab, and pin the widget so it stays over the game.
2. Start the screenshot helper, then the run straight after:
   `uv run python spikes/F2.2-presentmon/overlay_shots.py runs/overlay-shots 12 30`
   (12 full-screen shots, 30 s apart, named by clock time), and
   `uv run --env-file .env python -m game_smoke_tester games.toml`.
   Keep the game in front until it closes: the overlay measures the
   foreground app.
3. Open `runs/<time>/report.html`. Under FPS: average FPS, 1% low and a
   stutter count, a chart over the whole session with the dashed 30 FPS
   line, and its table. Any frame drop or stutter issues are listed, and
   each jumps the video to a moment that looks like it.
4. Session time 0 is the clock time of the `Recording video.mp4` line in
   `tester.log`; the play period is `reached_gameplay_after_s` plus
   `played_s` from the run log's result line. For each screenshot whose
   last 60 s are all inside the play period, read the widget's AVG FPS
   and compare it with the mean of the run log's `fps` lines over the same
   60 s: within 10%.
5. Check `1-<game>/frame_times.csv` exists and `presentmon.log` has no
   `error` line (its elevation warning is normal), and that no
   `presentmon.exe` is left running afterwards (Task Manager). Intel's
   graphics software runs its own `PresentMonService` all the time; it
   isn't the tester's.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-25 | 43eda78 | Partial | **South of Midnight** (`runs/20261125-105108/`, $0.151, played): the report showed FPS over time, average 110.0, 1% low 69.9 and 0 stutters for 184 s of play (owner: looks good); play seconds 98-139 FPS. The overlay was watched by eye, giving a 20-200+ range but no average, so the 10% comparison wasn't possible. The 200+ fits the menus (up to 240 FPS); nothing under 37 FPS was measured all session, so the 20 likely came from launch or close, outside the session. `presentmon.log` normal; no `presentmon.exe` left. |
| 2026-11-25 | 43eda78 | Pass | F2.2 Done when, **South of Midnight** (`runs/20261125-111801/`, $0.122, played): report average 118.1, 1% low 80.1, 1 stutter (73.4 ms at 1:41) for 187 s of play. Game Bar's 60 s AVG FPS from 4 screenshots fully inside play (`runs/overlay-shots/`) against the report's FPS for the same 60 s: 104 vs 104.4, 111 vs 112.8, 120 vs 120.9, 128 vs 128.8, all within 2% (10% allowed). Clicking the stutter in the report jumped the video to a visible hitch, as if a frame was skipped (owner). `presentmon.log` normal; no `presentmon.exe` or trace session left. Finding: the video was 198.1 s for a 229.8 s session (the first run's was 231.7 s for 233.4 s), with the GPU at 97-100% and the widget and screenshots running; the tester took 37 s after the session to stop it. |

---

## Phase 1 exit run

**What to check:** Phase 1's exit criteria (Phases table in
`docs/requirements.md`) on a real run: one command runs the agent
unattended on one installed game listed in the config; it reaches
gameplay within 5 minutes, plays for 3, and produces `report.html` with
video, the agent's decisions, issues and FPS; every claim in the report
matches the video. A lag stretch the report flags as "video lag" is
acceptable (B5, owner 2026-11-25). About $0.20.

**Steps:**
1. Close games. Run `uv run --env-file .env python -m game_smoke_tester games.toml`
   and leave the PC alone, the game in front. Note the exit code.
2. From the run log's result line: gameplay reached within 300 s, played
   at least 180 s, outcome `played`.
3. Open `runs/<time>/report.html`: video, every step with its screenshot,
   the issue list, the FPS summary and chart. Watch the video beside the
   steps and check each claim (steps, issues, FPS) against it; inside a
   flagged video-lag stretch the picture may trail the steps by up to the
   flagged amount.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-25 | 6b4f62b | Pass | **South of Midnight** (`runs/20261125-144708/`, $0.192, 57 calls): exit code 0, unattended; gameplay after 40.7 s, played 183.1 s, outcome `played`. Report: video 224.6 s for a 223.8 s session (1152 x 720), 57 decisions with screenshots and no problems, FPS average 110.6, 1% low 69.2, 0 stutters, with the chart; issues: two flagged video-lag stretches (1:27 for 2.2 s, up to 1.3 s behind; 1:46 for 103.8 s, up to 9.5 s behind). Owner: the report matches the video; the flagged lag is fine. Finding: the verdict reads "played the full time with no issues" while the issue list shows the video-lag entries (B8). |

---

## Phase 2 exit run

**What to check:** Phase 2's exit criteria (Phases table in
`docs/requirements.md`) on a real run: one command runs 3 to 5 installed
games unattended and produces a report with a results table and a section
per game; it reaches gameplay in more than half of them; every claim in
the report matches the video. About $0.80, 25 minutes hands off.

**Steps:**
1. `games.toml` with the five Phase 2 games and their play hints. Close
   other windows. Run `uv run --env-file .env python -m game_smoke_tester games.toml`
   and leave the PC alone until it ends. Note the exit code.
2. From each game's result line: gameplay reached within 300 s, played
   about 180 s.
3. Open `runs/<time>/report.html`: the results table, then each game's
   section. Watch each video beside its steps and check every claim
   (verdict, issues, FPS) against it.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-30 | 653c1f3 | Fail | `runs/20261130-130629/`, nobody touched the PC. Exit code 0, 28 min 38 s, 133 model calls, $0.436. All five reached gameplay (South of Midnight 2:05, Silksong 1:11, Hi-Fi RUSH 2:50, Vampire Survivors 2:37, Indiana Jones 2:21) and played about 3 minutes. Verdicts: Pass, Fail, Pass, Pass, Warning (Indiana Jones: 25 FPS average, a frame drop, 131 stutters). Fails "every claim matches the video": Silksong's Fail came from three false freezes, Hornet attacking in place (B13). 14 model calls timed out (504 DEADLINE_EXCEEDED); the agent carried on, but gameplay took longer to reach than in the F1.6 run. In Silksong the model thought Hornet was trapped in the cage and attacked it for about 2 minutes (she was in front of the broken cage); its hint's "attack it with X first" didn't help. |
| 2026-11-30 | 4361a7b | Fail | `runs/20261130-140319/`, after B13's fix and Silksong's new hint; nobody touched the PC. Exit code 0, 27 min 57 s, 138 model calls (9 timed out, 504), $0.472. All five reached gameplay (South of Midnight 1:31, Silksong 1:02, Hi-Fi RUSH 2:01, Vampire Survivors 4:19, Indiana Jones 1:12) and played about 3 minutes. Verdicts: Pass, Pass, Pass, Fail, Warning (Indiana Jones: 24.8 FPS average, a frame drop, 134 stutters). Silksong: no false freezes (B13 fixed). Fails "every claim matches the video": Vampire Survivors' Fail came from a false freeze on its Game Over screen after a timed-out model call (B14). |
| 2026-11-30 | 0459b96 | Pass | `runs/20261130-145601/`, after B14's fix; nobody touched the PC. Exit code 0, 24 min 11 s, 164 model calls (3 timed out), $0.598. All five reached gameplay (South of Midnight 1:10, Silksong 0:48, Hi-Fi RUSH 1:37, Vampire Survivors 2:47, Indiana Jones 0:56) and played about 3 minutes. Verdicts: Pass, Pass, Pass, Pass, Warning. Issues: South of Midnight two flagged video-lag stretches (B5; 2:48 for 19.7 s, up to 6.7 s behind); Indiana Jones a frame drop for its whole play (lowest 23 FPS, average 24.7) and 131 stutters, as expected of the GPU stress test. No freezes or black screens. Owner: the report matches the videos. |

---

## Phase 4 exit run

**What to check:** Phase 4's exit criteria (Phases table in
`docs/requirements.md`): from the panel, on one monitor and on two, a demo
run of one game comes to the front and plays without a click; each step
shows live (screenshot, action, reason, the model call and its reply); the
report opens when it ends; the demo script is rehearsed with the panel.
On the way it does the browser checks for F5.1, F5.2 and F5.3 and the
rehearsal for S4.1.2 AC1, so record a result in each of those sections
too. There's no recording (S4.1.2 AC2 dropped 2026-12-07, owner). Three
demo runs of South of Midnight, about $0.50 in all.

**Steps:**
1. Start the panel: `uv run --env-file .env python -m game_smoke_tester.panel`,
   then open http://127.0.0.1:8765. Close everything else and mute
   notifications.
2. **No run, free.** Do F5.1's steps 2-4 (the game list, past runs,
   keyboard and zoom), then F5.2's steps 2, 3 and 6 (Start… with no game,
   the dialog and Cancel, the keyboard; Esc closes the dialog, don't start
   a run).
3. **Run 1, Stop and the live feed (about $0.10).** Clicking is allowed:
   this run is stopped anyway. Tick South of Midnight, pick Demo and start
   it. Do F5.2's step 4, then F5.3's steps 2-5 (switch to the browser to
   watch the feed, refresh it mid-run, zoom to 200%), then F5.2's step 5
   (Stop).
4. **Run 2, the rehearsal on one monitor (about $0.21).** Do "Before you
   start" in `docs/demo-script.md` with the browser maximised. Start a
   timer, press Start run and follow the script out loud. Don't touch the
   mouse or keyboard until the game closes. Check: the game came to the
   front with no click (the run log has no "isn't in front" note), it
   reached gameplay and closed itself, "Finished" and Open report showed,
   the report's video plays and a click on a step jumps it there, and the
   whole script took about 5 minutes. Note where it ran long or a click
   landed wrong.
5. **Run 3, the rehearsal on two monitors (about $0.21).** The game opens
   on the main display; put the panel on the other one. Repeat step 4, and
   check that the live feed keeps up beside the game and that the mouse
   wheel scrolls the panel without taking the game's focus.
6. Optional: with Narrator (Win+Ctrl+Enter), a step's screenshot reads as
   "Screenshot at <time>" (F5.3's step 5).

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-12-07 | 98340d8 | Pass | Three South of Midnight demo runs from the panel, $0.245 in all. Run 1 (`runs/20261207-092430/`, $0.007): stopped by hand, see F5.2 and F5.3. Run 2, one monitor (`runs/20261207-092847/`, $0.104): came to the front with no click (no "isn't in front" note), gameplay at 1:53, then ended as agent error after 47 s of play: 3 model calls failed in a row with 503 UNAVAILABLE ("high demand" at Gemini; 14 of 26 calls failed). Run 3, two monitors (`runs/20261207-093418/`, $0.134): came to the front with no click, gameplay at 1:05, played 60 s, closed itself; 9 of 26 calls failed with 503. Both rehearsals: the feed kept up, "Finished" and Open report showed, the report's video played and step clicks jumped it, the script took about 5 minutes (owner). The 503s led to a new story (stop the run on the 4th 503, naming the model). Narrator (step 6) not done. |

---

## NFR3 — The tester's cost to the game's FPS

**What to check:** capture, recording and monitoring lower the game's
average FPS by no more than 10%, compared with the same scene without
them. At the end of each phase.

**Steps:**
1. Close games. Run
   `$env:PYTHONPATH = "."; uv run python spikes/phase1-exit/fps_overhead.py 4 15 150`
   (no model calls). It launches the game, waits 150 s, then alternates
   15 s windows without (A) and with (B) the tester's window capture,
   video recording and watchdog, PresentMon measuring throughout, and
   compares each B with the A windows either side.
2. Keep the game in front and leave the PC alone (about 5 minutes).
3. Only pairs whose two A windows agree within 5% count; the mean cost of
   those must be 10% or less. On South of Midnight the title screen first
   runs at a cap of about 240 FPS, where the tester's cost hides, then
   after about 2 minutes moves to a GPU-limited scene at about 105 FPS:
   wait for that (150 s) before measuring.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-11-25 | 6b4f62b | Not valid | First try, one 60 s window each (A, B, A): A 238.2, B 203.0, A 107.4 FPS. The scene changed between the windows (the capped title screen, then the heavier scene), so no comparison holds. Led to the alternating method. |
| 2026-11-25 | 6b4f62b | Not valid | Alternating 15 s windows from 20 s after launch: two clean pairs at the 240 FPS cap showed no cost (-0.1%), but a capped game hides it; the scene then changed. |
| 2026-11-25 | 6b4f62b | Pass | Alternating 15 s windows from 150 s, in the GPU-limited scene: A 108.0, 107.8, 107.7, 107.0, 107.5; B 103.4, 103.4, 101.8, 103.3 FPS. Cost per pair 4.2, 4.0, 5.2, 3.7% (A drift at most 0.6%): **mean 4.3%**, within 10%. PresentMon runs in every window, so its own cost isn't included. |
| 2026-11-30 | 34e3621 | Pass | Phase 2 recheck, the picture watch added to B (`spikes/phase1-exit/fps_overhead.py`, as during play). From 150 s, GPU-limited scene: A 104.2, 103.7, 103.4, 103.3, 103.3; B 101.1, 101.1, 98.8, 100.7 FPS. Cost per pair 2.7, 2.4, 4.4, 2.5% (A drift at most 0.5%): **mean 3.0%**, within 10%. |

---

## F4.1 — Demo package

### S4.1.1 — README

**What to check:** AC1: the README covers what the tester does and why,
what it needs, setup, the run command, a tour of the report, and its limits
and non-goals, and an interviewer gets the idea from its top half in about
2 minutes. AC2: no secrets, gamertag or other personal details. AC3: "What
it costs" explains calls per game × cost per call, with measured numbers,
the caps, the price the cap counts at, and the model choice.

**Steps:**
1. Read `README.md` on GitHub (the diagram only renders there), as an
   interviewer would: stop after "What you get" and say what the tester
   does.
2. Read the rest, and check each item above.
3. Search it for a key, a gamertag, an email address or a name other than
   the repo owner's GitHub account.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-12-03 | 0da63ec | Pass | The owner read the draft and asked for two changes, both made before the merge: a "Why" section at the top (no mention of interviews; a proof of concept along the lines of a tool built at Xbox) and "How it was built" covering the standard, the agent's rules and the tool's guardrails. Owner: good with it (AC1, AC3). AC2: no key, email or gamertag in the README or the demo script; the only personal detail is the GitHub account in the standard's link, and the Xbox line, the owner's choice. |

### S4.1.2 — Demo script (F4.1 Done when)

**What to check:** AC1: following `docs/demo-script.md` on the saved runs
shows the results table, a game's video beside the agent's steps, a jump
from an issue, the FPS chart and Indiana Jones' Warning, in about 5
minutes. (AC2, the recording, was dropped 2026-12-07 by the owner.)

**Steps:**
1. Do "Before you start" in the script.
2. Rehearse it with a timer. Note where it runs long or a click lands
   wrong.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-12-03 | 0da63ec | Not run | The script is written (`docs/demo-script.md`). Not rehearsed or recorded: the owner set F4.1 to Done without them; they happen with the panel's demo in Phase 4. |
| 2026-12-07 | 98340d8 | Pass (AC1) | Rehearsed with the panel in the Phase 4 exit run, on one monitor (run 2) and on two (run 3): about 5 minutes (owner). The live part was hit by Gemini 503s (see the exit run), the saved-runs part went as written. AC2 dropped 2026-12-07. |

---

## F5.1 — Panel and game list

### The page in a browser

**What to check:** the panel's page shows the games and past runs as the
routes give them (the automated tests read the routes, not the drawn
page), and meets the panel's accessibility checklist
(`docs/accessibility.md`): keyboard only, visible focus, zoom 200%.

**Steps:**
1. Run `uv run --env-file .env python -m game_smoke_tester.panel` and open
   http://127.0.0.1:8765.
2. Check each game's last verdict, date and cost against the newest run in
   `runs/` that has it, and that "Open report" opens that game's section.
3. Check the past runs, newest first, and that each report opens and its
   video plays when you press Play (it doesn't start by itself).
4. With the keyboard only: Tab through every link, with the focus always
   visible. Zoom to 200%: nothing is cut off.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-12-07 | 98340d8 | Pass | Done in the Phase 4 exit run. Owner: games, last results and past runs as expected; the reports open and their video plays when Play is pressed (it doesn't start by itself, by design: `controls preload="metadata"`; step 3 reworded). Keyboard and zoom fine. |

## F5.2 — Start a run

### Start and Stop from the page

**What to check:** the Run section works in a browser, by mouse and by
keyboard: the dialog shows the games, the length and the cost cap before
anything starts; Stop ends the run; the report link appears when it ends.
The automated tests drive the routes, not the drawn page.

**Steps:**
1. Start the panel and open http://127.0.0.1:8765.
2. Press Start… with no game ticked: it says to pick one, and nothing
   starts.
3. Tick one game, pick Demo, press Start…: the dialog names the game, "a
   demo run" and the cap from `games.toml`. Cancel: nothing starts.
4. Start it: "Running (folder)…" shows, Start is greyed out and Stop
   works. The game plays.
5. Press Stop: "Stopping…", then "Finished (folder)." with an Open report
   link, and the game closes. The lists below refresh.
6. With the keyboard only: Tab to the boxes, Space ticks them, the arrow
   keys pick the length, Enter on Start… opens the dialog, Tab moves
   between its buttons, Esc closes it.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-12-07 | 98340d8 | Pass | Done in the Phase 4 exit run. Owner: Start… with no game, the dialog and Cancel, the keyboard and Esc as expected. Run 1 (`runs/20261207-092430/`): Stop gave "Stopping…", then "Finished" with Open report, and the game closed (run log: stopped by user). |

### S5.2.2 AC2 — South of Midnight from the panel

**What to check:** started from the panel, with the browser in front,
South of Midnight comes to the front by itself and takes the agent's input
from its title screen, with no click. This also answers the open question
from the Phase 2 exit run, whether it needs a click. Costs about $0.10 (a
demo run of one game).

**Steps:**
1. Start the panel and open http://127.0.0.1:8765, with the browser
   maximised in front of everything.
2. Tick South of Midnight, pick Demo, Start…, then Start run. Don't touch
   the mouse or keyboard after that.
3. Check that the game's window comes to the front when it opens.
4. Check that the agent gets past the title screen and menus with no
   click. The run log has no "isn't in front" note
   (`runs/<folder>/1-south-of-midnight/run_log.jsonl`).
5. When it ends: "Finished" and the report link on the page.

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-12-03 | 4fac18f | Pass | `runs/20261203-123956/`, a demo run started from the panel with the browser in front. Owner: the game came to the front by itself. Run log: no "isn't in front" note. The agent went through the menus with no click: B at 0:08 ("B to skip" on the splash), past the content warning, A on Continue at 0:27, gameplay at 0:46, then 63 s of play (the demo's 1 minute). 27 calls, $0.213 (the estimate was $0.10: a demo still spends about 45 s in menus). South of Midnight ignored the close request and was ended after 15 s, as before. This answers the Phase 2 question: started this way, it needs no click. |

## F5.3 — Live feed

### The live feed in a browser

**What to check:** the Live section in a browser during a run: the
automated tests read `/api/run/live`, not the drawn page.

**Steps:**
1. Start the panel, open http://127.0.0.1:8765 and start a demo run of the
   stand-in game or a real one.
2. Steps appear at the top within a second or two, each with its
   screenshot, time, screen type, action, cost and reason. Issues and notes
   show in their own lines.
3. While the model is being asked, "Asking the model… N s" counts up, then
   the step appears with its reply under "Model's reply".
4. Refresh the page mid-run: the feed catches up with the steps so far.
5. Zoom to 200%: the steps stack, nothing is cut off. With a screen
   reader, each screenshot reads as "Screenshot at <time>".

**Results:**

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-12-07 | 98340d8 | Pass | Done in the Phase 4 exit run (runs 1-3). Owner: steps showed live with screenshot, action, reason and cost; "Asking the model…" counted up then the reply showed; refresh caught up; 200% zoom fine. The failed calls of runs 2 and 3 showed as problems. Screen reader not checked. |
