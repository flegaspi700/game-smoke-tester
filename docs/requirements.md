# Requirements

What this project builds, and how you know each piece is done. Format and
rules: the standard's `requirements.md`.

## Vision

Game Smoke Tester answers "does this game run well on my PC?" without a
person sitting through it. Point it at installed PC Game Pass games. For
each one, it launches the game, uses a vision model and a virtual Xbox
controller to get from the title screen into gameplay, and plays for a few
minutes, heading for the game's objectives like a player: an optional
short hint per game in the config says what its objectives look like and
how to use them, and the agent notices when it's stuck and tries something
else. A local page lists the games, starts runs and shows the agent's
steps live. It records video of the whole session and measures frame rate and
stutter. It also watches for crashes, freezes, black screens and "not
responding" windows. Each run ends in a report: a results table across
games, plus per-game video showing what the agent saw and why it pressed
what it pressed. It's for the owner first, as a proof of concept to demo in
interviews. Success: a live or recorded demo where it tests 3 to 5 real
games unattended and the report is right about each one.

**Non-goals:** playing well or finishing games; scripted walkthroughs
or hints tied to one place in a game's story (a hint says what objectives
look like, not where they are); online or multiplayer games; finding bugs
in game code; Remote Play, Cloud Gaming and consoles; games outside PC
Game Pass (for now); reusing code from the old
`game-ai-harness` (ideas carry over, code doesn't).

**Constraints:** Windows 11, this PC only. Single-player and offline games
only (virtual input can trip anti-cheat and risk the account). Games come
from the owner's own PC Game Pass library. Vision model API calls cost
money, so each run needs a cost cap. Game screenshots and video stay on
this PC, out of the repo. Solo, vibe-coded with Claude Code. No code taken
from a previous employer.

## Phases

| Phase | Goal | Exit criteria | Status | Started | Finished |
|---|---|---|---|---|---|
| 1 - One game end to end | Smoke-test one real PC Game Pass game, start to finish | One command runs the agent unattended on one installed game listed in the config. It reaches gameplay within 5 minutes, plays for 3, and produces `report.html` with video, the agent's decisions, issues and FPS. Every claim in the report matches the video. | Done | 2026-11-23 | 2026-11-25 |
| 2 - 3 to 5 games, demo-ready | The same, across 3 to 5 games, ready to demo | One command runs 3 to 5 installed games unattended and produces a report with a results table and a section per game. It reaches gameplay in more than half of them, and every claim in the report matches the video. | Done | 2026-11-25 | 2026-11-30 |
| 3 - Demo-polished | The agent plays better, on the best model for the job, with fewer rough edges, and a demo is ready to present | On a fresh run of the five games with the chosen model, Phase 2's exit criteria still hold (the owner checks every claim against the video). In Silksong, the run log and video show a combined action or move plan getting Hornet onto a ledge or past an obstacle. No game loses more than 2 steps to failed model calls. The owner presents the demo from the README's script in about 5 minutes. | Done | 2026-11-30 | 2026-12-07 |
| 4 - Control panel | Run and watch the tester from a page on this PC, ready for an online demo | From the panel, on one monitor and on two: the owner starts a demo run of one game, which comes to the front and plays without a click; watches each step live (screenshot, action, reason, the model call and its reply); and opens the report when it ends. The demo script is rehearsed with the panel (S4.1.2 AC1). | Done | 2026-12-03 | 2026-12-07 |

**Phase 2 plan (owner, 2026-11-25):** planned end 2026-12-02. Games: South
of Midnight, Hollow Knight: Silksong, Hi-Fi RUSH, Vampire Survivors, and
Indiana Jones and the Great Circle as a GPU stress test (Towerborne left
out: online services conflict with the offline-only constraint). Order:
S1.6.4 (configure the games), S1.7.2 (the offline replay check), F1.6, F1.7
(design first), S1.7.6 (added 2026-11-26), F3.3 and F3.4 (with B8), then F2.3. B4 and B7 are fixed
when they recur; B5's CPU encoding is later than Phase 2.

**Phase 3 plan (owner, 2026-11-30):** planned end 2026-12-07. The same five
games. Order (the model first, as it may change play quality and
timeouts): F1.8 (choose the model), F1.9 (fewer lost steps), F1.10
(design first), then B5 and B4 through `/fix-bug`, then F4.1 last, so the
demo shows the final state.
Changed 2026-12-03 (owner): F4.1 first, from the saved runs, so the
tester can be shown now; then B5, B4 and the exit run. F4.1 Done the same
day without the rehearsal and recording (S4.1.2 AC1, AC2); they move to
Phase 4, so the exit criterion's recording is met there. The demo script
moves to the exit run's report once it's done.

**Phase 4 plan (owner, 2026-11-30):** planned end about 2026-12-21. The
panel is for this PC only (`127.0.0.1`): online interviews share the
screen, and a second monitor isn't always there, so it works on one
monitor (the game comes to the front while it plays) and better on two
(the live feed beside the game). F5.1's design covers the server, pages
and data the other features share. F4.1's demo script is updated for the
panel.

**Phase 4 change (owner, 2026-12-03):** started while Phase 3 is still
open (B5, B4 and its exit run remain). F5.4 (add and remove games, with the
online check) moves out of Phase 4 to the backlog, and with it S5.2.1 AC5,
which needs that check. Games are still added by editing `games.toml`.

**Change (owner, 2026-12-07):** no recording of the demo. S4.1.2 AC2 is
dropped, and the recording comes out of Phase 3's and Phase 4's exit
criteria. The demo is presented live from the panel.

**Phase 3 done (owner, 2026-12-07), without its exit run:** "what's built
is enough to show". Met: Silksong's criterion, in S1.10.4's real run on the
chosen model (`runs/20261130-180552/`: at 50 s a combined move got Hornet up
onto the upper left ledge; `docs/manual-tests.md`, S1.10.4); and the demo,
rehearsed from the script with the panel in about 5 minutes in the Phase 4
exit run (S4.1.2 AC1), which the owner counted for this phase. Waived: the
fresh run of the five games with the chosen model (the last was Phase 2's
exit run, 2026-11-30, on Gemini 3.8 Flash), and with it the check that no
game loses more than 2 steps to failed model calls (that morning's demo runs
lost 14 and 9 of 26 to Gemini 503s, which led to S1.9.2). B4 and B5 were
closed as won't fix.

**Phase 4 done (owner, 2026-12-07):** its exit criteria were met in the
Phase 4 exit run (`docs/manual-tests.md`, 2026-12-07): three South of
Midnight demo runs from the panel, on one monitor and on two. F5.4 stays
in the backlog. The Gemini 503s seen in that run led to S1.9.2.

## Epics, features and stories

Defaults used below, all configurable: play time 3 minutes, menu timeout
5 minutes, cost cap $2 per run, FPS floor 30, stutter = a frame over 50 ms,
hang = "not responding" for 5 s, freeze and black screen = 10 s.
Precondition for every game: the owner has launched it once by hand, so
first-run prompts are done.

Most automated tests use a **stand-in game**: a small test app that shows
scripted screens, reacts to controller input, and can be told to crash,
hang, freeze or go black. Tests against real games are `[manual]`.

### E1 — Play a game unattended

Launch a game from the config, get from its title screen into gameplay
with a vision model and a virtual controller, play for a set time, and
close it.

### F1.1 — Controller spike (Phase 1)

**Done when:** [manual] on this PC, a script's virtual Xbox controller
moves through the menus of at least one installed PC Game Pass game, and
the result is logged in `docs/decisions.md`.
**Design:** not needed

#### S1.1.1 — Spike: does virtual controller input reach Game Pass games?

**Story:** Technical — prove a virtual Xbox controller can drive PC Game
Pass games on this PC before anything is built on it.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [manual] Given a script has plugged in a virtual controller and an installed offline Game Pass game is at its title screen, when the script presses A and pushes the left stick, then the game responds (the highlight moves or the screen advances); recorded with the game's name in `docs/manual-tests.md`.
- [x] AC2 [manual] Given an installed Game Pass game, when the script runs against it once with the game window focused and once without, then the result for each (works, partly, doesn't) is recorded. (Changed from two games on 2026-11-24, owner's call: South of Midnight only for now.)
- [x] AC3 [manual] Given the script ends or is stopped with Ctrl+C, when Windows' Game Controllers list (`joy.cpl`) is checked, then the virtual controller is gone.

**Notes:** Throwaway code. The controller driver is a new dependency:
logged decision first. If input doesn't reach games, revisit the decision
of 2026-11-23. The result feeds `/stack`. A second game can be tried
later with the same script, if a run turns one up.

### F1.2 — Launch and close games (Phase 1)

**Done when:** [integration] given a config listing one game, the launcher
starts it, finds its window within the launch timeout, and closes it,
leaving no game process running.
**Design:** docs/design/F1.2.md (Approved 2026-11-24)

#### S1.2.1 — Read the games config

**Story:** As the owner, I want to list the games to test in a config
file, so that a run tests exactly those games.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given a config with one game (name, launch target, optional play time and menu timeout), when it's loaded, then the game is returned with the defaults filled in (play 3 min, menu timeout 5 min).
- [x] AC2 [unit] Given a missing file, an empty game list, a game with no name or launch target, or a game with an app ID but no process name, when it's loaded, then loading fails with a message naming the file and the problem, and nothing is launched.
- [x] AC3 [unit] Given a play time, menu timeout or cost cap that's zero, negative or not a number, when it's loaded, then loading fails naming the field, and the game when the field belongs to one.

#### S1.2.2 — Launch a game and find its window

**Story:** As the owner, I want the tester to start a game and find its
window, so that it knows what to capture and watch.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given the stand-in game's launch target, when it's launched, then its process and main window are returned within the launch timeout (default 120 s).
- [x] AC2 [manual] Given the Phase 1 game's launch target, when it's launched, then the window found is the game's own, not a launcher's or splash screen's.
- [x] AC3 [integration] Given a launch target that doesn't exist, or a program that shows no window before the timeout, when it's launched, then launching fails with the reason and no process it started is left running.

**Notes:** Builds the first version of the stand-in game
(`tests/stand_in_game.py`).

#### S1.2.3 — Close the game

**Story:** As the owner, I want the tester to close each game when it's
done, so that the PC is left as it was.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given a running game, when it's closed, then it's asked to close and its process has exited within 15 s.
- [x] AC2 [integration] Given a game that ignores the request, when 15 s pass, then its process tree is ended and the result notes it was forced.
- [x] AC3 [integration] Given a game that has already exited, when it's closed, then closing succeeds without an error.

### F1.3 — Virtual controller (Phase 1)

**Done when:** [integration] a scripted sequence (press A, hold B for 1 s,
left stick up for 2 s) is read back by Windows as input from a virtual
Xbox controller, and the controller is gone afterwards.
**Design:** docs/design/F1.3.md (Approved 2026-11-24)

#### S1.3.1 — Controller actions

**Story:** Technical — a small set of actions the agent can ask for: press
a button, hold a button, push a stick in a direction for a time, wait.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given a virtual controller, when each action is performed, then Windows reads back the matching input state for as long as the action lasts.
- [x] AC2 [unit] Given an unknown button, an unknown stick direction, or a duration of 0 or less or over 10 s, when the action is asked for, then it's rejected with the reason and nothing is pressed.
- [x] AC3 [unit] Given the controller can't be plugged in (driver missing, or plug-in fails 3 times), when a controller is started, then it fails with the reason.

#### S1.3.2 — Never leave inputs stuck

**Story:** As the owner, I want every input released and the controller
unplugged however a run ends, so that nothing keeps pressing buttons on my
PC.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given a button held and a stick pushed, when the program raises an error mid-action, then all inputs are released and the controller is unplugged.
- [x] AC2 [manual] Given the controller in use (a run, or the controller demo), when it's stopped with Ctrl+C, then `joy.cpl` shows no virtual controller within 2 s.

### F1.4 — Vision agent (Phase 1)

**Done when:** [manual] from the Phase 1 game's title screen, the agent
reaches gameplay within 5 minutes, plays for 3, and every decision it made
(screenshot, action, reason) is in the run log.
**Design:** docs/design/F1.4.md (Approved 2026-11-24)

#### S1.4.1 — Capture the game window

**Story:** Technical — grab the game window's picture so the model can see
it.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given the stand-in game's window, when it's captured, then an image of its content area is returned, scaled down to the size sent to the model.
- [x] AC2 [integration] Given the window is minimised or closed, when it's captured, then "no frame" is returned with the reason, without raising an error.

#### S1.4.2 — Decide the next action from a screenshot

**Story:** As the owner, I want the vision model to look at the screen and
pick the next controller action with a reason, so that the agent can get
through menus and play.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given a screenshot, a goal ("reach gameplay" or "play") and the last few actions, when the (faked) model replies in the expected format, then an action, a reason and a screen type (menu, loading, cutscene, gameplay, other) are returned.
- [x] AC2 [unit] Given a reply that's empty, malformed or names an unknown action, when it's parsed, then a safe default (wait 1 s) is returned and the problem is logged.
- [x] AC3 [unit] Given the model call fails or takes longer than 30 s, when deciding, then the safe default is returned and the error logged; after 3 failures in a row the game ends as "agent error".
- [x] AC4 [integration] Given a saved screenshot of a real title screen, when the real model is called, then a valid action is returned. (Costs money: run on demand, not in every test run.)

#### S1.4.3 — Get to gameplay, then play

**Story:** As the owner, I want the agent to get from the title screen into
gameplay and then keep playing for the play time, so that the game is
tested where it matters.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given a faked game whose screens go title, menu, loading, gameplay, when the loop runs, then it records "reached gameplay" with the time taken and then plays for the play time.
- [x] AC2 [unit] Given a single "gameplay" reading between menu readings, when the loop runs, then gameplay isn't counted as reached (it takes 2 in a row).
- [x] AC3 [unit] Given gameplay is never reached, when the menu timeout passes, then the loop stops and records "didn't reach gameplay".
- [x] AC4 [unit] Given a watchdog reports a crash or hang, when the loop is running, then it stops within one step.
- [x] AC5 [unit] Given the agent is playing, when the model asks for Start or Back, then the safe default is used instead and the refusal is logged.

#### S1.4.4 — Cost cap

**Story:** As the owner, I want a run to stop calling the model once it
has spent the cap, so that a run can't run up a bill.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given a cap of $2 and each call's cost from its token usage and the model's price, when spending reaches the cap, then no further calls are made and the game ends as "stopped: cost cap".
- [x] AC2 [unit] Given no cap in the config, when a run starts, then the $2 default applies.
- [x] AC3 [unit] Given a run, when it ends, then the run log has the number of calls and the total spend.

#### S1.4.6 — Play with purpose

**Story:** As the owner, I want the agent to follow the game's objectives
and on-screen prompts while it plays, so that a demo shows it playing like
a player, not wandering.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given the "play" goal, when the prompt is built, then it tells the model to look first for objective markers, waypoints and button prompts and head for them, and to press the button an on-screen prompt shows.
- [x] AC2 [unit] Given earlier replies that included a note (such as "Y = inspect" or "B closes popups"), when the next step is decided, then the notes so far (up to 10, newest kept) are sent with the prompt.
- [x] AC3 [manual] Given South of Midnight from its title screen, when the agent reaches gameplay and plays for 3 minutes, then the run log shows it heading for an on-screen objective or prompt more than once, and pressing the button a prompt shows; recorded with the cost per game. (Narrowed 2026-11-25, owner: the owner's judgement that the play is purposeful moved to S1.4.7.)

**Notes:** From the owner's observations of the first F1.4 run
(2026-11-24): it wandered after its first interaction and ignored the
game's indicators. Build after F1.5. Changes the F1.4 design (a notes
field in the reply; possibly medium thinking while playing, if the cost
and speed allow), through its Changes list.

#### S1.4.7 — Reach the game's objectives

**Story:** As the owner, I want the agent to reach the objective markers
it sees, not just head for them, so that a demo shows it playing like a
player.
**Status:** Dropped (2026-11-25: moved to F1.7, stories S1.7.1-S1.7.5)

**Acceptance criteria:**
- [ ] AC1 [manual] Given South of Midnight from its title screen, when the agent reaches gameplay and plays for 3 minutes, then it reaches the objective markers it sees, and the owner judges the play purposeful; recorded with the cost per game.

**Notes:** Phase 2 (demo-ready); not needed for Phase 1's exit. Split from
S1.4.6 AC3 on 2026-11-25: after S1.4.6 the agent moved faster, went for
prompts and pressed them, and kept useful notes, but didn't reach all the
markers, and the owner didn't judge the play purposeful
(`runs/20261125-135155/`). Needs a `/brainstorm` on how before more
criteria and a design; ideas so far: medium thinking while playing
(decisions 2026-11-25, play with purpose), a short plan kept across steps,
tracking a marker until it's reached, and noticing when the same action
isn't working (it tried A, X and Y on one marker with no prompt).

#### S1.4.5 — Run log

**Story:** As the owner, I want a log of everything the tester saw and
did, so that the report can be built from it and checked against it.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given a session, when it's logged, then the run log (JSON lines) starts with a meta line (game, settings, start time, versions), has a line per agent step (time, screen type, action, reason, cost, screenshot file) and per issue, and ends with a result line.
- [x] AC2 [unit] Given a run that stops abruptly, when the log is read, then every line written so far is complete (each line is flushed as it's written).
- [x] AC3 [unit] Given any run, when the log is written, then no line contains the API key.

**Notes:** Moved from S3.1.2 (2026-11-24): F1.4's Done when needs the run
log. Built before S1.4.3.

### F1.5 — One-game run command (Phase 1)

**Done when:** [manual] one command with a one-game config runs launch,
agent, play and close on the Phase 1 game, and leaves a run folder with
the run log and screenshots. (F3.1 and F3.2 add the video and
`report.html`; changed 2026-11-24.)
**Design:** docs/design/F1.5.md (Approved 2026-11-24)

#### S1.5.1 — Run command

**Story:** As the owner, I want one command that runs the whole test for
the games in my config, so that a run needs nobody at the PC.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [e2e] Given a config with the stand-in game and a faked model, when the command runs, then a run folder appears with the game's run log (meta, steps, result) and screenshots, and the exit code is 0.
- [x] AC2 [e2e] Given a bad config, when the command runs, then it exits non-zero with the config error and creates no run folder.
- [x] AC3 [e2e] Given the model API key isn't set, when the command runs, then it stops before launching anything and names the missing environment variable.

#### S1.5.2 — Stop cleanly

**Story:** As the owner, I want a run that's stopped or breaks to clean up
and still leave a report, so that I can see what happened.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [e2e] Given a run in progress, when Ctrl+C is pressed, then the controller is unplugged, the game closed, and the game's run log ends with a result line marking it "stopped by user"; the exit code is 130.
- [x] AC2 [e2e] Given an unexpected error in any component mid-run, when it happens, then the same cleanup runs, the error is in the game's result line and in `tester.log`, and the exit code is 1.

#### S1.5.3 — Close the game even if the tester is killed

**Story:** As the owner, I want a launched game to be closed even when the
tester itself is killed outright (Task Manager, closing its console, an
external kill), so that a crashed or killed run doesn't leave a game
running.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given the stand-in game launched by command, when the tester's process is killed outright, then the game's processes have ended within 5 s.
- [x] AC2 [manual] Given South of Midnight launched by the run command, when the tester's process is ended from Task Manager, then the game is closed within 5 s, or at the latest when the next run starts; recorded in `docs/manual-tests.md`.

**Notes:** Found 2026-11-24: Ctrl+C on a `!` command in Claude Code ended
the tester outright, and South of Midnight kept running (the virtual pad
was dropped by the driver). Needs an addition to the F1.5 design before
building: command launches can keep their job object open with "end
processes when the job closes"; Game Pass games are started by Windows
outside the tester, so they need another way (for example a small helper
that outlives the tester, or adding the game to a job once found).

### F1.6 — Multi-game runs (Phase 2)

**Done when:** [manual] one command runs 3 to 5 games from the config one
after another with nobody touching the PC, and a problem in one game
doesn't stop the others.
**Design:** not needed

#### S1.6.1 — Run games in sequence

**Story:** As the owner, I want the run to go through every game in the
config, so that one command tests my whole list.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [e2e] Given a config with 3 stand-in games where the second crashes, when the command runs, then all 3 run and each has its own result.
- [x] AC2 [e2e] Given a game that fails to launch, when the run reaches it, then it's recorded as "didn't launch" and the run moves on.

#### S1.6.2 — Clean slate between games

**Story:** Technical — each game starts with no leftovers from the one
before.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given the previous game left a process running, when the next game is about to start, then that process is ended first and this is noted in the run log.
- [x] AC2 [integration] Given the previous game ended in any way, when the next starts, then the controller has no inputs held.

#### S1.6.3 — Run-wide cost cap

**Story:** As the owner, I want the cost cap to cover the whole run, so
that 5 games still can't spend more than the cap.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given the cap is reached during game 2 of 4, when the run continues, then game 2 ends "stopped: cost cap" and games 3 and 4 are marked "skipped: cost cap" without being launched.

#### S1.6.4 — Configure the Phase 2 games

**Story:** Technical — the five Phase 2 games in `games.toml`, each ready
for unattended runs.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [manual] Given South of Midnight, Hollow Knight: Silksong, Hi-Fi RUSH, Vampire Survivors and Indiana Jones and the Great Circle, each launched once by hand (first-run prompts done, a save to continue from where needed), when each has its `app_id` and `process` in `games.toml`, then the launcher starts and closes each one; recorded per game in `docs/manual-tests.md`.
- [x] AC2 [manual] Given `games.example.toml`, when it's updated, then it lists the five games' `app_id` and `process` as examples, with no keys or personal data.

**Notes:** Chosen 2026-11-25 by the owner from the installed games;
Towerborne left out (online services). `app_id` from `Get-StartApps`;
`process` from Task Manager or the game's `MicrosoftGame.config`.

### F1.7 — Reach the game's objectives (Phase 2)

**Done when:** [manual] on South of Midnight from its title screen, the
agent reaches the objective markers it sees and uses their prompts, and
the owner judges the play purposeful; recorded with the cost per game.
**Design:** docs/design/F1.7.md (Approved 2026-11-26)

From the S1.4.7 brainstorm (decisions 2026-11-25, reaching objectives):
optional per-game text hints, a target kept across steps, and a rule for
noticing it's stuck. Replaces S1.4.7.

#### S1.7.1 — Per-game play hint

**Story:** As the owner, I want to give each game a short hint about what
its objectives look like and how to use them, so that the agent knows what
to head for.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given a game with a `play_hint` in `games.toml`, when the play prompt is built, then it includes the hint as that game's hint.
- [x] AC2 [unit] Given a game with no hint, when the play prompt is built, then it's unchanged.
- [x] AC3 [unit] Given a hint that's empty, not text, or longer than 500 characters, when the config loads, then it fails with a message naming the game and the field.

#### S1.7.2 — Offline replay check

**Story:** Technical — check the hint changes what the model does at an
objective marker, before building the stuck rule.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [manual] Given the saved frames at South of Midnight's circle marker (`runs/20261125-135155/`), when each is sent to the model with and without the hint, then the replies are recorded side by side with their cost, and the owner judges whether the hint makes it approach until a prompt shows. About $0.05.

**Notes:** Tests the brainstorm's riskiest assumption (recognition vs
steering). Can run on S1.7.1's hint before the rest of F1.7.
Run before F1.7's design, as research for it (owner, 2026-11-25): a
spike and a recorded result, nothing added to the app.

#### S1.7.3 — Keep a target across steps

**Story:** As the owner, I want the agent to keep heading for the same
objective until it reaches it or gives up, so that it doesn't wander off
halfway.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given a reply in play that names a target, when the next step is decided, then the prompt says "Current target:" with it.
- [x] AC2 [unit] Given a reply that marks the target reached or abandoned, when the next step is decided, then no target is sent.
- [x] AC3 [unit] Given a target that's blank, not text, or longer than 200 characters, when it's kept, then it's ignored, ignored, or cut to 200 characters.
- [x] AC4 [unit] Given a kept target and a reply that names none, when the next step is decided, then the kept target is still sent.
- [x] AC5 [unit] Given a play step sent with a target, when it's logged, then its run-log line has "target".
- [x] AC6 [unit] Given a kept target and a reply that names a different one without marking the kept one reached or abandoned, when the next step is decided, then the kept target is still sent.

**Notes:** AC6 added 2026-11-26 after S1.7.5's first run, where the agent
switched between several visible circles about 8 times (owner's choice,
decisions 2026-11-26, after S1.7.5's first run).

#### S1.7.4 — Notice when stuck

**Story:** As the owner, I want the agent to notice when it's repeating
itself without effect, so that it tries something else instead of getting
stuck.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given 3 steps in play with any action but a wait, each followed by a gameplay screenshot that changed under 10% of the screen, when the next step is decided, then the prompt says it seems stuck and lists those 3 actions.
- [x] AC2 [unit] Given steps in play where the screen changes, when the next step is decided, then nothing about being stuck is added.
- [x] AC3 [unit] Given steps while reaching gameplay (menus, loading), when the next step is decided, then the stuck check doesn't apply.
- [x] AC4 [unit] Given two identical screenshots, or two black frames, when the change is measured, then it's 0 without an error; given a black frame after a lit one, then it's large.
- [x] AC5 [unit] Given a step whose prompt had the stuck notice, when it's logged, then its run-log line has "stuck": true.

**Notes:** Criteria changed 2026-11-26 in F1.7's design (owner): AC1 counts
any action but a wait, not only presses, and drops "at the same target"
(in the 2026-11-26 run Silksong's agent pushed the stick into a wall and
its stated aim changed while stuck); its threshold was measured
(`spikes/F1.7-frame-change/`) and its tag is now `[integration]`. AC4
reworded; AC5 added. S1.7.3 got AC4 and AC5.

#### S1.7.5 — Reach objectives on South of Midnight

**Story:** As the owner, I want to see the agent reach and use South of
Midnight's objectives, so that the demo shows it playing like a player.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [manual] Given South of Midnight from its title screen with its hint, when the agent reaches gameplay and plays for 3 minutes, then it reaches objective markers it sees and uses their prompts more than once, and the owner judges the play purposeful; recorded with the cost per game.

**Notes:** S1.4.7's check, now with the hint, the kept target and the
stuck rule.

#### S1.7.6 — Walk around obstacles

**Story:** As the owner, I want the agent to go around furniture and walls
in its way instead of pushing into them, so that it reaches objectives
sooner.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given the "play" goal, when the prompt is built, then it tells the model to walk around something blocking the straight line to its target, on the open side, rather than push into it.
- [x] AC2 [manual] Given the saved frames where Hazel faces the kitchen counter (`runs/20261126-121719/` around 138-141 s, `runs/20261126-114657/` around 90-128 s), when each is sent with and without the guidance, then the replies are recorded side by side with their cost, and the owner judges whether it picks a way around. About $0.05.

**Notes:** Added 2026-11-26 by the owner after S1.7.5's runs: Hazel kept
walking into the kitchen counter on the straight line to a circle (about
6 s and 40 s lost), not stuck by the rule, as the camera kept moving.
Option A of decisions 2026-11-26 (walking around obstacles). Built before
F3.3 (owner). AC2 passed weakly (2026-11-30, `docs/manual-tests.md`):
the guidance does no harm but changed little on the replayed frames; it
may need rewording if bumping into obstacles shows up in later runs.

### F1.8 — Choose the vision model (Phase 3)

**Done when:** [manual] the side-by-side comparison is recorded, the
owner's choice is logged, and a real run uses the chosen model.
**Design:** not needed

#### S1.8.1 — Compare models on saved frames

**Story:** Technical — compare `gemini-3.8-flash` with cheaper or newer
models on the moments that went wrong, so the model is chosen on evidence
before its price doubles on 2027-01-01.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [manual] Given about 20 frames from the three Phase 2 exit runs (Silksong's cage and walls, Vampire Survivors' crowds, Indiana Jones facing walls, a menu, the Game Over screen) and the models `gemini-3.8-flash`, `gemini-3.5-flash-lite` and any newer one available then, when the replay runs, then a side-by-side table with each reply, its latency and its cost is recorded (about $0.20).
- [x] AC2 [manual] Given that table, when the owner compares them, then the choice is logged as a decision, with each model's price from 2027.
- [x] AC3 [manual] Given a model that times out or fails on a frame, when it's replayed, then the failure is counted in the table instead of stopping the comparison.

**Notes:** Like S1.7.2's and S1.7.6's replays (`spikes/`). Prices on
2026-11-30: 3.8 Flash $0.75 / $3.75 per million tokens to 2026-12-31,
then $1.50 / $7.50; 3.5 Flash-Lite $0.30 / $2.50. Result (2026-11-30):
`gemini-4-hydrogen` chosen (decisions); `gemini-nano-banana-2.1`, also
tried, is an image model and can't reply in text.

#### S1.8.2 — Use the chosen model

**Story:** As the owner, I want the agent to use the model chosen in
S1.8.1, so that runs get its play, speed and price.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given the chosen model, when the agent calls it, then that model's ID is used and the cost is worked out at its prices.
- [x] AC2 [manual] Given one real game, when it's run, then it reaches gameplay and the cost per call is as expected.
- [x] AC3 [unit] Given the "reach gameplay" goal, when the instructions are built, then they tell the model to pick Continue, Resume or Load on a title or main menu, and to start a new game only when there's none of those. (Added 2026-11-30, owner: on Hydrogen's first real run the agent followed the old "start a new game" and started one in South of Midnight.)

**Notes:** Only if the choice isn't `gemini-3.8-flash`; otherwise Dropped.
The owner also raised the run's cost cap to $3 in the games config
(2026-11-30): Hydrogen's first run cost $0.41 a game, about $2.05 for five.

### F1.9 — Fewer lost steps (Phase 3)

**Done when:** [integration] with a fake model that times out once and
then answers, the step uses the answer and the run log notes the retry.
**Design:** not needed

#### S1.9.1 — Retry a timed-out call once

**Story:** As the owner, I want a timed-out model call tried again once,
so that a slow reply doesn't cost the agent a step (14, 9 and 3 timeouts
in the Phase 2 exit runs).
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given a call that times out, when the agent decides, then it retries once and the step uses the retry's reply, with both calls' cost counted.
- [x] AC2 [unit] Given two timeouts in a row, when the agent decides, then it falls back to a short wait with the problem noted, as now.
- [x] AC3 [unit] Given an unusable reply (not a timeout), when the agent decides, then there's no retry.
- [x] AC4 [unit] Given the cost cap reached during the step, when a retry would be needed, then there's no retry.

#### S1.9.2 — Stop the run when the model is overloaded

**Story:** As the owner, I want the run to stop on the model's 4th 503,
with the model named, so that a run doesn't keep playing blind and spending
money while the model is down (14 and 9 of 26 calls failed with 503
UNAVAILABLE in the Phase 4 exit run, 2026-12-07).
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given 3 calls in the run already answered 503 (not necessarily in a row), when a 4th answers 503, then the agent stops with an error naming the model: "gemini-4-hydrogen is unavailable: 4 calls answered 503 UNAVAILABLE; last: …".
- [x] AC2 [unit] Given 3 failed calls in a row, when the 3rd fails, then the error names the model: "3 model calls failed in a row (gemini-4-hydrogen); last: …".
- [x] AC3 [unit] Given the 4th 503 during game 2 of 4, when the run continues, then game 2 ends as an agent error and games 3 and 4 are marked "skipped: model unavailable" without being launched, as the run-wide cost cap skips games.
- [x] AC4 [integration] Given the run stopped this way, when it ends, then the game is closed, the pad unplugged and the report built, as on any agent error.

**Notes:** Added 2026-12-07 by the owner after the Phase 4 exit run. The
count is for the whole run (the run stops anyway). The owner chose
stopping over retrying a 503.

### F1.10 — Combined actions and move plans (Phase 3)

**Done when:** [manual] in a real Silksong run, Hornet gets onto a ledge or
past an obstacle with a combined action or a move plan, as the video
shows.
**Design:** docs/design/F1.10.md (Approved 2026-11-30)

#### S1.10.1 — Combined action

**Story:** As the owner, I want the agent to push a stick and press or
hold a button at the same moment, so that it can jump while moving, as
platformers need.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given a combined action, when it's checked, then a valid stick, direction, button and duration pass, and an optional `button_hold_s` that's above 0 and no longer than the move; anything missing, unknown or out of range is refused with the reason. (Changed 2026-11-30 with the design: `button_hold_s`.)
- [x] AC2 [integration] Given the virtual pad, when a combined action runs, then the stick and the button go down together, and both are released at the end.
- [x] AC3 [unit] Given the "play" goal, when the prompt is built, then it describes combined actions.

#### S1.10.2 — Move plans

**Story:** As the owner, I want one reply to give up to 3 actions done in
order with no model call between them, so that the agent can get around an
obstacle or up a ledge in one go, without 4-5 s between moves.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given a reply with 1 to 3 actions, when it's parsed, then all are kept in order.
- [x] AC2 [unit] Given a reply with more than 3 actions, or an invalid one among them, when it's parsed, then the reply's action must be good (or the whole reply is unusable, as now); among the `then` actions, bad ones are dropped, at most 2 are kept, and the plan lasts at most 10 s; what's dropped is noted. (Changed 2026-11-30 with the design.)
- [x] AC3 [unit] Given a stop signal (a crash or hang) during a plan, when the next action is due, then the rest of the plan is dropped.
- [x] AC4 [unit] Given Start or Back in a plan while playing, when it's performed, then they're refused, as for single actions.
- [x] AC5 [unit] Given the "reach gameplay" goal, when a reply has a `move` or `then`, then the `move` is refused (the safe wait, the problem noted) and `then` is dropped. (Added 2026-11-30 with the design: plans and combined actions only while playing.)

#### S1.10.3 — The run log and report show plans

**Story:** As the owner, I want the run log and report to show every action
of a plan, so that the report still says what the agent pressed.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given a step with a plan, when it's logged, then each of its actions is in the step line.
- [x] AC2 [unit] Given that step, when the report is built, then the steps panel lists the plan's actions in order.
- [x] AC3 [unit] Given an older run log with single actions, when the report is built, then it reads as before.

#### S1.10.4 — Try it on Silksong

**Story:** As the owner, I want to see combined actions and move plans
work on Silksong, so that I know they help before the exit run.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [manual] Given saved Silksong frames (the cage, the right-hand wall, a ledge), when they're replayed with the new prompt, then the replies are recorded and the owner judges whether they use combined actions or plans sensibly (about $0.05).
- [x] AC2 [manual] F1.10's Done when, on a real run.

**Notes:** The owner's Silksong notes (2026-11-30): jump, then press left or
right; sometimes hold the jump button.

### E2 — Watch for problems

Notice crashes, hangs, freezes, black screens and poor frame rates while a
game runs, with the time each happened.

### F2.1 — Crash and hang watchdogs (Phase 1)

**Done when:** [integration] against the stand-in game told to crash, then
to hang, each problem is recorded once with its type and time, and the
run ends that game and moves on.
**Design:** docs/design/F2.1.md (Approved 2026-11-25)

#### S2.1.1 — Detect a crash

**Story:** As the owner, I want to know when a game exits by itself, so
that crashes show up in the report.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given a game that exits by itself before the session ends, when it exits, then a "crash" issue is recorded with the time and exit code, and the session stops.
- [x] AC2 [integration] Given the game exits because the tester closed it, when it exits, then no crash is recorded.

#### S2.1.2 — Detect "not responding"

**Story:** As the owner, I want to know when a game stops responding, so
that hangs show up in the report.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given the game window stops responding for 5 s or more, when it happens, then a "hang" issue is recorded with its start time and duration.
- [x] AC2 [integration] Given it stops responding for less than 5 s, when it recovers, then nothing is recorded.
- [x] AC3 [integration] Given the window is still not responding 30 s after the hang is detected, when the limit passes, then the hang is recorded as not recovered and the session stops.

### F2.2 — Frame rate and stutter (Phase 1)

**Done when:** [manual] for the Phase 1 game, the report shows FPS over
time, average FPS, 1% low and a stutter count for the play period, and the
average is within 10% of what the Xbox Game Bar performance overlay shows
for the same play.
**Design:** docs/design/F2.2.md (Approved 2026-11-25)

#### S2.2.1 — Capture frame times

**Story:** Technical — record the time of each frame the game presents
during the session.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given the stand-in game rendering at a known rate, when frame times are captured for 10 s, then the measured average FPS is within 5% of that rate.
- [x] AC2 [integration] Given the frame-time tool is missing or fails to start, when the run starts, then the run carries on and the report says "FPS not recorded" and why.

#### S2.2.2 — FPS summary and frame drops

**Story:** As the owner, I want frame times turned into numbers I can
judge, so that I can see whether the game runs well.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given frame times from the play period, when they're summarised, then average FPS, 1% low FPS and FPS per second match hand-computed values.
- [x] AC2 [unit] Given a second with FPS under the floor (default 30), when summarised, then a "frame drop" issue is recorded with its time; back-to-back seconds merge into one issue with a duration.
- [x] AC3 [unit] Given frames longer than 50 ms, when summarised, then each counts in the summary's stutter count, and stutters in the same second are one issue with its time and count.
- [x] AC4 [unit] Given no frame times, or less than 1 s of them, when summarised, then the result is "not enough data", not numbers.

### F2.3 — Freeze and black-screen watchdogs (Phase 2)

**Done when:** [integration] against the stand-in game told to freeze its
picture, then to go black, during play, each is recorded once with its
type, time and duration.
**Design:** not needed (decision 2026-11-30: a watchdog thread on the
captured picture)

#### S2.3.1 — Detect a frozen picture

**Story:** As the owner, I want to know when the picture stops changing
while the agent is playing, so that freezes show up in the report.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given frames during play that stay the same (under 0.1% of pixels changing) for 10 s while the agent is sending input, when checked, then a "freeze" issue is recorded. (Changed 2026-11-30 from 1%, B13.)
- [x] AC2 [unit] Given a still picture while the agent isn't sending input or the screen type is menu or loading, when checked, then nothing is recorded.

#### S2.3.2 — Detect a black screen

**Story:** As the owner, I want to know when the screen goes black during
play, so that black screens show up in the report.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given frames during play where 98% or more of the pixels are near-black for 10 s or more, when checked, then a "black screen" issue is recorded with its start and duration.
- [x] AC2 [unit] Given a dark scene with some lit pixels, or a black screen shorter than 10 s (a fade), when checked, then nothing is recorded.

### E3 — Record and report

Keep a video and a log of every session, and turn them into a report that
shows what happened and why.

### F3.1 — Session recording (Phase 1)

**Done when:** [integration] after a run against the stand-in game, the
run folder holds a playable video of the whole session and a run log whose
times line up with it (an event logged at time t shows in the video at t,
give or take 1 s).
**Design:** docs/design/F3.1.md (Approved 2026-11-24)

#### S3.1.1 — Record video

**Story:** As the owner, I want a video of each game session, so that I
can check what the report says.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given a game window, when it's recorded for 30 s, then an MP4 of 30 s (give or take 1 s) at up to 1080p plays in a standard player.
- [x] AC2 [integration] Given the window closes mid-recording, when the recording stops, then the video up to that point is kept and plays.
- [x] AC3 [integration] Given the video encoder is missing, when the run starts, then the run carries on without video, and the game's result line says why. (Changed 2026-11-24: the report shows it through S3.2.2 AC3.)
- [x] AC4 [e2e] Given the run command runs the stand-in game, when it finishes, then the game's folder holds `video.mp4` covering the session. (Added 2026-11-24 from F1.5.)

#### S3.1.2 — Run log

Moved to **S1.4.5** (2026-11-24), so the agent (F1.4) can write to it.

### F3.2 — Run report (Phase 1)

**Done when:** [manual] after a one-game run, `report.html` opens offline
in a browser and shows the verdict, the video with the agent's decisions
beside it in step, an issue list where clicking an issue jumps the video
to it, and an FPS chart; every claim checked against the video. (The issue
list and FPS chart are checked with a sample run folder until F2.1 and F2.2
record them; changed 2026-11-24.)
**Design:** docs/design/F3.2.md (Approved 2026-11-24)

#### S3.2.1 — Verdict

**Story:** As the owner, I want one verdict per game, so that I can see
at a glance whether it runs well.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given a run log with a crash, hang or freeze, when the verdict is worked out, then it's Fail.
- [x] AC2 [unit] Given only frame-drop, stutter or black-screen issues, when the verdict is worked out, then it's Warning.
- [x] AC3 [unit] Given gameplay wasn't reached, or the game stopped for the cost cap, an agent error or the user, with no Fail issue, when the verdict is worked out, then it's Inconclusive with the reason.
- [x] AC4 [unit] Given gameplay was reached and played for the full time with no issues, when the verdict is worked out, then it's Pass.
- [x] AC5 [unit] Given an empty run log or one with no result line, when the verdict is worked out, then it's Inconclusive, "run incomplete".

#### S3.2.2 — Report page

**Story:** As the owner, I want a report page per run, so that I can show
the results and the evidence together.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given a run folder, when the report is built, then `report.html` shows the game, verdict, time to gameplay, play time, FPS summary and chart, cost, issue list and video, and works offline from the folder.
- [x] AC2 [manual] Given an issue in the list, when it's clicked, then the video jumps to that time.
- [x] AC3 [integration] Given the video or FPS data is missing, when the report is built, then it shows "not recorded" and why instead of breaking.
- [x] AC4 [e2e] Given the run command finishes, is stopped with Ctrl+C, or hits an unexpected error, when it ends, then `report.html` is in the run folder and shows each game's outcome and any error. (Added 2026-11-24 from F1.5.)

#### S3.2.3 — The agent's reasoning beside the video

**Story:** As the owner, I want to see what the agent saw and why it
pressed what it pressed as the video plays, so that I can show how it
works.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [manual] Given the video playing, when it reaches each agent step, then the decision panel highlights that step (screenshot thumbnail, screen type, action, reason).
- [x] AC2 [integration] Given a run log with 500 agent steps, when the report is built, then it's built in under 1 s and every thumbnail loads lazily. (Changed 2026-11-24: the browser timing is AC3.)
- [x] AC3 [manual] Given that report, when it's opened in a browser, then it's usable within 3 s.

### F3.3 — Results across games (Phase 2)

**Done when:** [manual] after a multi-game run, the report opens on a
results table with one row per game, each linking to that game's section.
**Design:** not needed

#### S3.3.1 — Results table

**Story:** As the owner, I want a table of results across games, so that
I can compare them at a glance.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given a run of several games, when the report is built, then the table has one row per game: name, verdict, time to gameplay, average FPS, 1% low, issue count, cost; plus the run's total cost and duration.
- [x] AC2 [integration] Given a game that was skipped or didn't launch, when the report is built, then its row shows the reason and no numbers.

### F3.4 — Report refinements (Phase 2)

**Done when:** [manual] on a real multi-game report, a recovered hang
shows as a Warning, stutters show their counts, and clicking a second on
the FPS chart (or pressing Enter on its table row) jumps the video there.
**Design:** not needed

#### S3.4.1 — A recovered hang is a Warning

**Story:** As the owner, I want a hang the game recovered from to be a
Warning, not a Fail, so that a short stall doesn't fail a game that then
played fine.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given a run log whose only problem is a hang with `"recovered": true`, when the verdict is worked out, then it's Warning with the reason "1 hang (recovered)".
- [x] AC2 [unit] Given a hang with `"recovered": false`, when the verdict is worked out, then it's Fail, as before.
- [x] AC3 [unit] Given an older run log whose hang has no `recovered` field, when the verdict is worked out, then it's Fail, as before.

**Notes:** Changes F3.2's verdict rules (decisions 2026-11-24, report;
2026-11-25, hangs): log a decision when built. Logged: 2026-11-30, A
recovered hang is a Warning.

#### S3.4.2 — Stutter counts in the issue list

**Story:** As the owner, I want each listed stutter to say how many frames
it covers, so that I can tell a single hitch from a rough patch.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given a stutter issue with `"count": 3`, when the issue list is built, then it reads "stutter at 2:21 (3 frames)".
- [x] AC2 [unit] Given a stutter with a count of 1, or none (an older run log), when the issue list is built, then it reads "stutter at 2:21".

#### S3.4.3 — Jump the video from the FPS chart

**Story:** As the owner, I want to click a moment on the FPS chart and see
the video there, so that I can see what caused a dip.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [unit] Given a report with FPS lines and a video, when it's built, then each second in the FPS table is a button that jumps the video to that second.
- [x] AC2 [unit] Given a game with FPS lines but no video, when the report is built, then there are no jump buttons.
- [x] AC3 [manual] Given a real report, when the owner clicks a point on the chart, or presses Enter on a table row, then the video jumps to that second; the accessibility checks (NFR5) are rechecked.

### E4 — Show it in an interview

A demo the owner can present: what the tester does, a run's report, and
how it decided, in about 5 minutes.

### F4.1 — Demo package (Phase 3)

**Done when:** [manual] the owner follows the README's demo script from a
saved run in about 5 minutes, and records it.
**Design:** not needed

#### S4.1.1 — README

**Story:** As the owner, I want a README that explains the tester, so that
an interviewer (or I, later) can understand it quickly.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [manual] Given the README, when the owner reads it, then it covers what the tester does and why, what it needs (Windows 11, PC Game Pass, ViGEmBus, PresentMon, a Gemini key), setup, the run command, a tour of the report, and its limits and non-goals.
- [x] AC2 [manual] Given that README, when it's checked, then it has no secrets, gamertag or other personal details.
- [x] AC3 [manual] Given the README, when the owner reads its "What it costs" section, then it explains how a run's cost is worked out (calls per game x tokens per call x price), with measured numbers from real runs (calls and cost per game and per call), the per-run and run-wide caps and why they use the 2027 prices, and how the chosen model changes it (S1.8.1's results). (Added 2026-11-30, owner: interview-ready cost explanation.)

#### S4.1.2 — Demo script

**Story:** As the owner, I want a short demo script,
so that I can present the tester in an online interview without
improvising.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [manual] Given the script, when the owner rehearses it on a saved run, then it shows the results table, a game's video beside the agent's steps, a jump from an issue, the FPS chart and Indiana Jones' Warning, in about 5 minutes.
- [ ] ~~AC2 [manual] Given a rehearsed script, when the owner records it (Xbox Game Bar or OBS), then the recording is kept on the PC, out of the repo, and its location is noted in `docs/manual-tests.md`.~~ Dropped 2026-12-07 (owner): no recording needed.

**Notes:** Updated for the panel in Phase 4. Set to Done by the owner on
2026-12-03 with AC1 and AC2 not checked: the script is written, but the
rehearsal and recording weren't done. They're left unticked, and happen
with the panel's demo in Phase 4.

### E5 — Control panel

A page on this PC that lists the games, starts runs and shows the agent's
steps live, for running and demoing the tester without the command line.

### F5.1 — Panel and game list (Phase 4)

**Done when:** [e2e] the panel command starts a page on `127.0.0.1` only,
listing the games in `games.toml` with each one's last result, and linking
past reports.
**Design:** docs/design/F5.1.md (Approved 2026-12-03) — also covers the
server, pages and data F5.2 and F5.3 share

#### S5.1.1 — Panel server

**Story:** As the owner, I want `python -m game_smoke_tester.panel` to
start a page on this PC, so that I can use the tester from a browser.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given the panel started, when it listens, then it's on `127.0.0.1` only, never on other network interfaces.
- [x] AC2 [integration] Given its port already in use, when the panel starts, then it says so and how to pick another port.
- [x] AC3 [integration] Given the page, when it loads, then nothing comes from the internet.

#### S5.1.2 — Games and past runs

**Story:** As the owner, I want the page to list my games and past runs,
so that I can see where each game stands.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given `games.toml` and run folders in `runs/`, when the page loads, then each game shows its last verdict, date and cost, and each past run links its report.
- [x] AC2 [unit] Given no `games.toml`, when the page loads, then it says to copy `games.example.toml`.
- [x] AC3 [integration] Given 50 past runs, when the page loads, then they're listed in under 1 s.

### F5.2 — Start a run (Phase 4)

**Done when:** [e2e] with the stand-in game and the fake model, Start runs
it and the report link appears when it ends.
**Design:** docs/design/F5.1.md (Approved 2026-12-03)

#### S5.2.1 — Start and stop a run

**Story:** As the owner, I want to start and stop a run from the page,
normal or a short demo run, so that I can test games, or show a live run in
an interview in a few minutes.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given the game list, when the owner picks games and a normal or demo length (about 1 minute of play), then the cost cap is shown and the run starts once confirmed.
- [x] AC2 [integration] Given a run going, when Start is pressed again, then it's refused.
- [x] AC3 [e2e] Given a run going, when Stop is pressed, then it ends cleanly: the game closed, the pad unplugged, the report built.
- [x] AC4 [unit] Given no API key, when Start is pressed, then it says so before anything starts.
- [ ] ~~AC5 [unit] Given a game marked online, when it's picked, then the run needs an extra confirmation.~~ Moved out 2026-12-03 (owner) with F5.4, whose online check it needs.

#### S5.2.2 — Bring the game to the front

**Story:** As the owner, I want the game brought to the front when it
launches, so that it takes the controller's input although I clicked Start
in the browser.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given another window in front, when the stand-in game is launched, then it ends up in front.
- [x] AC2 [manual] Given South of Midnight started from the panel, when it reaches its title screen, then it takes the agent's input without a click.

**Notes:** Windows limits which programs can bring a window to the front;
the design looks into it. Also answers the open question of whether South
of Midnight needs a click.

### F5.3 — Live feed (Phase 4)

**Done when:** [e2e] during a stand-in run, each step shows on the page
within 2 s of being logged.
**Design:** docs/design/F5.1.md (Approved 2026-12-03)

#### S5.3.1 — Steps and issues live

**Story:** As the owner, I want to watch the agent's steps and the issues
as they happen, so that I can show how it works during a run.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given a run going, when a step or issue is logged, then the page shows it: the screenshot, screen type, action, reason and cost of a step, or the issue and its time.
- [x] AC2 [integration] Given the page refreshed mid-run, when it reloads, then it catches up with every step so far.
- [x] AC3 [integration] Given 500 steps, when they're shown, then the page stays responsive.

#### S5.3.2 — Model calls

**Story:** As the owner, I want to see each model call and its reply, so
that I can show what the model was asked and what it answered.
**Status:** Done

**Acceptance criteria:**
- [x] AC1 [integration] Given a call in progress, when the page shows it, then it says the model is being asked, with a timer, then shows the reply.
- [x] AC2 [integration] Given a timeout, retry or unusable reply, when it happens, then the page shows it as such.
- [x] AC3 [unit] Given reply text holding markup, when it's shown, then it's escaped, and the API key never appears.

**Notes:** The run log records the model's raw reply for this (a format
change, in the design).

### F5.4 — Add and remove games (backlog: out of Phase 4, 2026-12-03)

**Done when:** [manual] the owner adds a game from the installed list and
removes one, and `games.toml` still loads.
**Design:** needed, not written: F5.1's design leaves F5.4 out

#### S5.4.1 — Pick from installed apps

**Story:** As the owner, I want to pick a game from my installed apps, so
that I don't type app IDs and exe names.
**Status:** Backlog

**Acceptance criteria:**
- [ ] AC1 [integration] Given the installed Store apps, when the owner adds a game, then they're listed with a search box (Windows doesn't say which apps are games).
- [ ] AC2 [integration] Given the picked app, when its files can be read, then its exe name is found; when they can't, the owner is asked for it.

#### S5.4.2 — Add and remove games

**Story:** As the owner, I want to add and remove games from the page, so
that the game list stays current without editing files.
**Status:** Backlog

**Acceptance criteria:**
- [ ] AC1 [unit] Given an added or removed game, when `games.toml` is written, then it loads, and the owner's comments and other games are kept.
- [ ] AC2 [unit] Given a change, when it's saved, then the old `games.toml` is backed up first.
- [ ] AC3 [unit] Given a bad entry (no name, a duplicate, a hint over 500 characters), when it's saved, then it's refused with the reason.

#### S5.4.3 — Online check

**Story:** As the owner, I want to be warned when a game I add looks like
an online game, so that I don't test one by mistake (virtual input can trip
anti-cheat).
**Status:** Backlog

**Acceptance criteria:**
- [ ] AC1 [integration] Given a game being added, when the check runs, then Gemini with Google Search says whether it needs an internet connection or online play, with its sources, and the call's cost is recorded.
- [ ] AC2 [unit] Given a search that can't tell, when the check goes on, then local signs are tried (such as the game's files naming online services), then the owner is asked.
- [ ] AC3 [manual] Given a known online game (Towerborne) and a known offline one (South of Midnight), when they're checked, then the answers are right.
- [ ] AC4 [unit] Given any answer, when the owner overrides it, then the owner's choice is kept, in `games.toml`.

**Notes:** Decision to log: Gemini search grounding and its cost.

## Non-functional requirements

| ID | Category | Requirement (measurable) | How verified | Status |
|---|---|---|---|---|
| NFR1 | Cost | A run never spends more than its cost cap (default $2) on model calls, and the provider has a spend alert at or below the monthly budget. | S1.4.4 and S1.6.3 tests; provider setting checked at the end of each phase | Met 2026-11-30 for Phase 2: S1.4.4's and S1.6.3's (run-wide) cap tests pass; $15 a month budget in Google AI Studio (owner, 2026-11-25); November's spend $3.99 |
| NFR2 | Safety | The virtual controller is unplugged within 2 s of a run ending in any way (finished, error, Ctrl+C). | S1.3.2 and S1.5.2 tests | Met 2026-11-30 for Phase 2 (those tests pass in the full suite; first met 2026-11-25) |
| NFR3 | Measurement | Capture, recording and monitoring lower the game's average FPS by no more than 10%, compared with the same scene without them. | [manual] A/B check at the end of each phase, in `docs/manual-tests.md` | Met 2026-11-30 for Phase 2: 3.0% (2.4-4.4% over 4 pairs) on South of Midnight's GPU-limited title scene, the picture watch included; PresentMon's own cost not included (Phase 1: 4.3%) |
| NFR4 | Security | No secrets in the repo or in run output; the dependency audit finds no known high-severity vulnerabilities. | Secret scan and audit command at the end of each phase; S1.4.5 AC3 | Met 2026-11-30 for Phase 2: `pip-audit` clean; the key pattern only in the tests' fakes, in files and history; the real key in no run output |
| NFR5 | Accessibility | `report.html` passes the checks in the standard's `accessibility.md` (keyboard use, contrast, a text alternative for the FPS chart). | Accessibility check at the end of each phase | Met 2026-11-30 for Phase 2 (the owner's recheck on F3.3's table and F3.4's jump buttons, `docs/accessibility.md`; Phase 1: 2026-11-25) |

## Bugs

| ID | Title | Found in | Severity | Status | Test |
|---|---|---|---|---|---|
| B1 | Launcher close tests fail now and then: the launch's parent process is still exiting | F1.2 (S1.2.3), found during F1.3 | Low (tests only) | Fixed | `tests/test_launcher.py`: `test_close_asks_the_game_to_close_and_it_exits`, `test_game_that_ignores_close_is_ended_and_noted_as_forced` |
| B2 | Window capture's crop takes in a line of window border | F1.4 (S1.4.1), found during F3.2 | Medium (every screenshot and video can carry a 1-pixel border line) | Fixed | `tests/test_capture.py`: `test_crop_has_no_window_border_wherever_the_window_is` |
| B3 | Test cleanup stops at a process that already exited, and leaves a stand-in game running | Test suite, found 2026-11-24 during F3.2 | Medium (flaky suite; a leftover process) | Fixed | `tests/test_tagged.py`: `test_a_process_gone_before_it_is_killed_does_not_stop_the_rest_being_ended` |
| B4 | A stand-in game sometimes shows no window within 30 s | Test suite, found 2026-11-24 during F3.2 (split from B3) | Medium (flaky suite) | Won't fix (2026-12-07, owner: seen once, in a test fixture; doesn't block testing or the demo) | Not yet reproduced on demand. Diagnostics: `tests/test_launcher.py`: `test_timeout_says_which_launch_processes_were_running_and_that_none_had_a_window`, `test_timeout_says_when_every_launch_process_had_already_exited`, `test_timeout_names_a_window_that_appeared_but_did_not_settle` |
| B5 | The video falls behind under a heavy GPU load: it ends early and drifts from the run log | F3.1 (S3.1.1), found 2026-11-25 during the F2.2 manual check | Medium (the report's step highlighting and click-to-jump can land late; the end of the session is missing from the video) | Won't fix (2026-12-07, owner: partly fixed; the remaining lag is recorded and listed in the report) | `tests/test_recorder.py`: `test_a_slow_encoder_is_recorded_as_video_lag_with_its_start_and_size`, `test_an_encoder_that_keeps_up_records_no_lag`; `tests/test_run.py`: `test_video_lag_is_written_to_the_run_log_as_an_issue` |
| B6 | The watchdog calls South of Midnight "not responding" while it runs normally | F2.1 (S2.1.2), found 2026-11-25 while investigating B5 | High (a real run can end with a false "stopped: hang" and a Fail verdict) | Fixed | `tests/test_watchdog.py`: `test_a_window_windows_calls_hung_but_that_still_answers_is_not_a_hang` |
| B7 | A PresentMon test failed once in a full suite run | F2.2 (S2.2.1), found 2026-11-25 during S1.5.3 | Low (tests only) | Fixed | `tests/test_frame_rate.py`: `test_trace_sessions_retries_a_failed_logman_listing`, `test_trace_sessions_fails_loudly_when_logman_keeps_failing` |
| B8 | The verdict says "no issues" while the report lists video-lag issues | F3.2 (S3.2.1) with B5's `video_lag` issues, found 2026-11-25 in the Phase 1 exit run | Low (the wording, not the verdict, is wrong) | Fixed | `tests/test_report_verdict.py`: `test_a_pass_with_only_tester_issues_listed_says_no_game_issues` |
| B9 | All four XInput slots fill with synthetic gamepads during long test runs | F1.6 (S1.6.2), found 2026-11-25 | Low (tests; might affect XInput-only games in multi-game runs, not seen yet) | Won't fix (2026-12-08, owner: tests only, never seen in a real run; likely caused by the Xbox app, outside the tester) | Not yet. Worked around in `tests/test_multi_game.py`'s S1.6.2 AC2 test, which checks the pad's own report |
| B10 | The report's summary gives the most expensive game's spend as the run's | F3.2 (S3.2.2) with F1.6's per-game spend, found 2026-11-30 during S3.3.1 | Medium (a multi-game report understates the run's cost) | Fixed | `tests/test_report_table.py`: `test_summary_spend_is_the_sum_of_every_games_spend` |
| B11 | Every game's FPS chart has the same title and description ids | F3.2 (S3.2.2) with F1.6's multi-game reports, found 2026-11-30 during S3.4.3 | Low (a screen reader reads the first game's chart description for every game's chart) | Fixed | `tests/test_report_fps.py`: `test_every_id_in_a_multi_game_report_is_unique` |
| B12 | PresentMon sometimes catches few or no frames from the stand-in game during a full suite run | F2.2 (S2.2.1), found 2026-11-30 during F3.4 and F2.3 | Low (tests only) | Closed: not a bug (the PC was in use) | Not reproduced with the PC idle (30 of 30 in a loop; a full suite of 390). Diagnostic: the stand-in's `--frame-log`, printed by the three tests when they fail; `tests/test_frame_rate.py`: `test_the_stand_in_logs_the_frames_it_flips_each_second` |
| B13 | A small character attacking in place in a 2D game is called a freeze | F2.3 (S2.3.1), found 2026-11-30 in the Phase 2 exit run | High (a game that ran fine gets a false Fail verdict, so the report contradicts its video) | Fixed | `tests/test_picture_watch.py`: `test_a_small_character_attacking_in_place_is_not_a_freeze` |
| B14 | A failed model call makes a still menu look like a freeze | F2.3 (S2.3.1) with F1.4's failed-call steps, found 2026-11-30 in the second Phase 2 exit run | High (a false Fail verdict, as B13) | Fixed | `tests/test_agent.py`: `test_a_failed_model_call_keeps_the_last_screen_type_for_the_picture_watch` |

**B14 — A failed model call makes a still menu look like a freeze**
- **Steps:** the second Phase 2 exit run, `runs/20261130-140319/`,
  Vampire Survivors: the character died at about 339 s and the Game Over
  screen (a still menu, waiting for REVIVE) showed; two model calls in
  that stretch timed out (504).
- **Expected:** no freeze: S2.3.1 AC2 leaves a still menu alone, and the
  model called the screen "menu" (373.6 s).
- **Actual:** "freeze at 339.2 s for 45.7 s", a Fail verdict. A failed or
  unusable model call's step has screen type "other" (vision.py's
  placeholder), and the agent passed it to the picture watch, overwriting
  "menu". With the agent's A press on the menu, the still Game Over screen
  then counted as a freeze.
- **Fix:** 2026-11-30: the agent passes a step's screen type to the
  picture watch only when the model's reply was used (no problem), so a
  failed call keeps the last real reading.

**B13 — A small character attacking in place in a 2D game is called a freeze**
- **Steps:** the Phase 2 exit run, `runs/20261130-130629/`, Hollow Knight:
  Silksong. The agent pressed X again and again with Hornet standing in
  front of the cage (about 77 s to 230 s).
- **Expected:** no freeze. The game was running: Hornet changed pose
  (slashing, crouching) and PresentMon recorded about 238 FPS.
- **Actual:** three "freeze" issues (at 72.6 s for 12.5 s, 95.6 s for
  21.8 s, 152.1 s for 102.9 s), so a Fail verdict the video contradicts.
  Hornet is small in a still 2D scene: attacking in place changed only
  0.1-0.8% of the picture, under S2.3.1's 1%.
- **Fix:** 2026-11-30: "still" is now under 0.1% of the pixels changing
  (the owner's choice, option 1; S2.3.1 AC1 changed; decision logged). A
  picture that has really stopped changes 0%. Replaying the exit run's five
  videos through the check: at 1%, Silksong's false freezes come back (the
  first at 72 s for 12.5 s, as in the run); at 0.1%, none in any game. The
  stand-in's real freeze is still caught (F2.3's acceptance test).

**B12 — PresentMon sometimes catches few or no frames from the stand-in game during a full suite run**
- **Steps:** run the full suite (`uv run pytest`). Seen twice on
  2026-11-30: on F3.4's branch about 10:52-11:04 (2 failed, 361 passed;
  the owner was using the PC then) and on F2.3's branch about 11:39-11:51
  (3 failed, 386 passed). A full run between them passed.
- **Expected:** PresentMon records the stand-in's frames (drawn through
  Direct3D at 60 FPS) for as long as it runs.
- **Actual:** "FPS not recorded: no frames from the game's process", or
  only the first 1-2.5 s of frames (1 `fps` line where 5 were expected;
  "159 frames recorded"). The same tests passed alone straight after.
- **Suspected (not confirmed):** PresentMon losing the stand-in's present
  events under load: a trace session left over or still ending from an
  earlier test (see B7), or the machine being busy. Not linked to F3.4 or
  F2.3: two of the tests drive `FrameTimeRecorder` directly.
- **Investigated 2026-11-30 (fix/B12 branch):**
  - PresentMon ran normally in all three failures: its log says "Started
    recording. Stopped recording." with no error.
  - In the failed run test, the stand-in's window stayed up and
    responsive: a fresh screenshot every 0.5 s for 6.5 s, no "window
    minimised", no hang. But its CSV has 2.6 s of unbroken frames, then
    none.
  - An experiment (5 s of PresentMon each way): uncovered 294 frames,
    covered by another window 295, minimised 0. A window opening behind
    another isn't the cause, and the screenshots rule out minimised.
  - Windows' System log in both failing runs shows only the Thunderbolt
    controller (`nhi`) going in and out of low power (41 and 46 events),
    which also happens in a passing run (16).
  - The three tests in a loop with the PC idle: 30 of 30 passed. The
    full suite with the PC idle (12:37-12:49): 390 passed.
  - Left open: whether the stand-in stopped presenting (something
    interrupting its Direct3D device) or Windows' event tracing dropped
    its present events.
  - The owner was using the PC heavily during both failing runs (10:52-11:04
    and 11:39-11:51), and it never failed with the PC idle.
- **Diagnostic added:** the stand-in's `--frame-log` writes, for each
  second, the frames it flipped and its slowest flip. The three tests
  print it when they fail. The next failure shows which: flips going on
  at 60 a second means PresentMon missed them; flips stopping, or a very
  slow flip, means the stand-in stopped presenting.
- **Closed 2026-11-30: not a bug.** The frame-rate tests time a window
  drawing through the GPU, like a benchmark, and heavy use of the PC
  disturbs them. `AGENTS.md` now says to leave the PC alone during the
  full suite. The diagnostic stays: if these tests fail on an idle PC,
  reopen B12 with the frame log.

**B11 — Every game's FPS chart has the same title and description ids**
- **Steps:** build a report for a run of two or more games with FPS
  lines, such as the F1.6 run's.
- **Expected:** each id in the page is unique, so each chart's
  `aria-labelledby` names its own title and description.
- **Actual:** every chart had `id="fps-title"` and `id="fps-desc"`; the
  second and later charts were labelled by the first one's.
- **Fix:** 2026-11-30 (F3.4's branch): the ids carry the game's number
  (`fps-title-2`).

**B10 — The report's summary gives the most expensive game's spend as the run's**
- **Steps:** open the F1.6 five-game run's report,
  `runs/20261126-102003/report.html`, as built at the end of that run.
- **Expected:** "model spend $0.784", what the run spent (`tester.log`:
  "Model calls: 235, spent $0.784").
- **Actual:** "model spend $0.199", Vampire Survivors' spend alone.
  `build_report` took the largest `spent_usd` of the result lines, right
  while that was the run's running total; since F1.6 each result line has
  the game's own spend.
- **Fix:** the sum of the games' spend (S3.3.1's branch, as the results
  table's total cost is the same number).

**B9 — All four XInput slots fill with synthetic gamepads during long test runs**
- **Steps:** run `uv run pytest tests/test_multi_game.py` (8 runs of the
  run command in a row, each plugging in and unplugging the virtual pad).
- **Expected:** the test's virtual pad gets an XInput slot and can be read
  back, as it can when the test runs on its own.
- **Actual:** late in the file, all 4 XInput slots were taken, each
  reporting the same slightly off-centre sticks; no real controller was
  connected, and a few minutes later all 4 were empty again. The pad had
  no slot, so `tests/xinput.py`'s `find_slot` couldn't find it. Likely the
  Xbox app's "XBOX Synthetic Gamepad Bus" (GameInput), which the helper's
  notes already say can add XInput controllers at any moment.
- **Worked around** in the S1.6.2 AC2 test, which checks the pad's own
  report instead of reading it back through XInput.
- **To watch:** whether games 2-5 of a real multi-game run still respond
  to the pad (F1.6's manual check). A game reading only XInput, with all
  4 slots taken, wouldn't see it; games using GameInput aren't limited.
- **Fix:** not known yet.
- **Won't fix (owner, 2026-12-08):** seen only in the test suite. In the
  five-game run on 2026-11-26 (`docs/manual-tests.md`), games 2-5 still
  responded to the pad. The likely cause, the Xbox app's synthetic gamepad
  bus, is outside the tester, and the S1.6.2 AC2 test's workaround stays.
  If a game in a real run stops responding to the pad, reopen it: check
  which XInput slots are taken when that game starts.

**B8 — The verdict says "no issues" while the report lists video-lag issues**
- **Steps:** a run whose only issues are `video_lag` (B5): the Phase 1
  exit run, `runs/20261125-144708/`.
- **Expected:** the verdict's reason doesn't contradict the issue list,
  for example "played the full time with no game issues".
- **Actual:** "Pass: played the full time with no issues", above an issue
  list showing two video-lag entries. The level (Pass) is right: video lag
  is the tester's, not the game's, and kinds the verdict doesn't know
  don't change it (F3.2).
- **Fix:** 2026-11-30 (F3.4's branch): a Pass with issues listed that the
  verdict doesn't count says "played the full time with no game issues";
  with no issues at all it still says "no issues".

**B7 — A PresentMon test failed once in a full suite run**
- **Steps:** run the full suite (`uv run pytest`). Seen once in 4 full
  runs on 2026-11-25 (on the S1.5.3 branch): "1 failed, 255 passed".
- **Expected:** `test_presentmon_ignoring_ctrl_break_is_killed_and_its_trace_session_ended`
  passes every time.
- **Actual:** it failed once; the failure's message wasn't kept. It then
  passed alone, in 3 runs of its file, and in 3 later full runs.
- **Suspected (not confirmed):** the test checks PresentMon's trace
  session exists 2 s after starting it; under the full suite's load,
  PresentMon may take longer to start it. Not obviously linked to S1.5.3,
  which doesn't change that path.
- **Seen again** 2026-11-30 in a full suite run on F3.4's branch ("1
  failed, 355 passed"), output kept. PresentMon was running (88 frames
  recorded), but the test's own `logman query -ets` failed: its listing
  ended "Error: The GUID passed was not recognized as valid by a WMI data
  provider." The test read that failed listing as "no session running".
  The test passed alone straight after. The same misreading could also
  let the test's final check ("no session left running") pass falsely.
- **Fix:** 2026-11-30: the tests' `trace_sessions()` treats a non-zero
  exit code or an "Error:" in the listing as a failure, tries 3 times 0.5 s
  apart, and raises if the listing never works.

**B6 — The watchdog calls South of Midnight "not responding" while it runs normally**
- **Steps:** run the run command on South of Midnight with the tests'
  fake model (`spikes/B5-video-lag/run_fake.py`, no model calls), or
  launch it and watch its window (`spikes/B6-false-hang/hang_probe.py`).
  The game sits at its title screen.
- **Expected:** no hang: the game renders about 230 FPS throughout and its
  title never shows "(Not Responding)".
- **Actual:** the fake-model run recorded "hang at 3.7 s for 15.2 s
  (recovered)", then "hang at 19.0 s for 35.1 s (not recovered)", and
  stopped the session ("stopped: hang") while PresentMon recorded 12,847
  frames in about 55 s. The probe saw `IsHungAppWindow` turn true at
  20.0 s and 59.6 s while the window was in front, kept its normal title,
  and answered a `WM_NULL` sent with `SendMessageTimeout` within 1 s every
  time.
- **Cause:** `IsHungAppWindow` (decisions 2026-11-25, hangs) judges a
  window by when its thread last fetched messages, and South of Midnight's
  window thread goes over 5 s without that while still answering messages
  sent to it. So Windows' check says hung when the game isn't.
- **Fix:** the watchdog pings the window instead (decisions 2026-11-25,
  hangs by our own ping): `WM_NULL` through `SendMessageTimeout` with a
  0.5 s timeout, twice a second; a window that doesn't answer for 5 s in a
  row is hung, from the first unanswered ping. The regression test makes
  `IsHungAppWindow` say hung on a responsive stand-in game. Checked on the
  real game: the same fake-model run then played its full 3 minutes with
  no hang. Also found: a game killed mid-hang loses its window before its
  process ends, so the exit is now checked after each ping and wins (a
  crash, with the hang not recovered).

**B5 — The video falls behind under a heavy GPU load: it ends early and drifts from the run log**
- **Steps:** a real run on South of Midnight (`runs/20261125-111801/`) with
  the Xbox Game Bar Performance widget pinned and a full-screen screenshot
  every 30 s (`spikes/F2.2-presentmon/overlay_shots.py`). The game ran
  uncapped at about 100-140 FPS with the GPU at 97-100%.
- **Expected:** the video is as long as the session (S3.1.1 AC1, AC4), and
  video time is wall time from `Recorder.started`, the run log's zero.
- **Actual:** the video is 198.1 s for a 229.8 s session. The tester took
  37 s after the session ended to stop the recorder and close the game
  (5 s in the run before, whose video was 231.7 s for 233.4 s). No "ffmpeg
  didn't finish" warning was logged.
- **Likely cause (not confirmed):** ffmpeg encoded slower than real time,
  so writes to its input pipe blocked and the writer thread fell behind.
  The writer catches up by writing the latest frame for every slot it's
  late on, so while it's behind, the picture at video time t was captured
  later than t. At the end, `Recorder.__exit__` waits for the writer and
  then ffmpeg, and the slots still due are never written.
- **Not reproduced (2026-11-25), in four free setups** on South of
  Midnight's title screen, measured with `spikes/B5-video-lag/`
  (`measure.py`: the capture and recorder alone; `run_fake.py`: the run
  command with the tests' fake model): recording alone; recording with
  the screenshot helper; the full run (agent, PresentMon, watchdog); and
  the full run with the Game Bar widget pinned. In every one the writer
  stayed within 1 frame of real time, each frame took 5-10 ms of its
  33 ms (converting 4-10 ms, writing to ffmpeg under 1 ms), the video
  matched the session, and the recorder stopped in 0.1-0.3 s. So the
  encoder keeps up when the game is on its title screen. Untested: real
  gameplay (GPU at 97-100%; NVENC shares the GPU) and the real model's
  work. A normal real run earlier the same day came out 1.7 s short
  (231.7 s for 233.4 s), a hint of mild lag in gameplay. Aside: with the
  widget pinned, PresentMon counted about 1,050 FPS on the title screen
  (about 200 without it); not looked into.
- **Parked (owner, 2026-11-25):** blocks no story. It could block Phase 1's
  exit ("every claim in the report matches the video"), so the Phase 1
  exit run measures the writer's lag at no extra cost (run it beside
  `run_fake.py`'s measuring, or add the same timings), and that decides
  whether B5 is fixed before Phase 1 closes.
- **Reproduced in a normal real run (2026-11-25, S1.4.6's AC3 run,
  `runs/20261125-135155/`):** no widget or screenshot helper, real model,
  real gameplay: the video is 219.9 s for a 227.8 s session, 7.9 s short.
  So real gameplay is enough, and B5 now looks like a blocker for Phase
  1's exit ("every claim in the report matches the video"). Next: the
  same kind of run with the writer's lag and timings measured (as in
  `spikes/B5-video-lag/`), to see whether ffmpeg or the conversion is the
  bottleneck.
- **Cause (2026-11-25, measured in a real run):** ffmpeg. Grabbing and
  converting each frame stayed at about 6 ms, but writing a frame to
  ffmpeg took 36-89 ms in stretches (normally 0.7 ms), so ffmpeg took
  about 11 frames a second and the writer fell up to 16.5 s behind,
  repeating an old picture meanwhile. `nvidia-smi`: the NVENC engine at
  1-3% while the game held the GPU's cores at 97-100%, so ffmpeg's GPU
  route waits for the busy GPU rather than running out of encoder.
- **Partly fixed (decisions 2026-11-25, lighter video encoding; owner):**
  720p, NVENC preset p1 at 4 Mbit/s, and each stretch more than 1 s
  behind recorded as a `video_lag` issue, which the report lists. Check
  run (`runs/20261125-142923/`, $0.172): one stretch at 185.2 s for
  20.1 s, up to 7.8 s behind (before: two stretches over about 75 s, up to 16.5 s),
  recorded by the new warning; the video otherwise kept up. Regression
  tests use `tests/slow_encoder.py`, a stand-in ffmpeg that takes 10
  frames a second.
- **Still open:** the video can run late while the game holds the GPU.
  Next, if it matters: CPU encoding (libx264 at 720p) verified with one
  real run, then per-frame timestamps.
- **Deferred to after Phase 1 (owner, 2026-11-25):** the encoding change
  (CPU encoding, then timestamps) is a later improvement. For Phase 1's
  exit, a lag stretch the report flags as "video lag" is acceptable: the
  report doesn't claim the video is in step there.
- **Won't fix (owner, 2026-12-07; decisions 2026-12-07, B5 won't fix):**
  it still happens on South of Midnight only (2 of its last 4 real runs, up
  to 5.7-6.7 s behind for 20-26 s; none in the other four games), and each
  stretch is already a `video_lag` issue in the run log and the report. CPU
  encoding and per-frame timestamps were offered and not taken.

**B4 — A stand-in game sometimes shows no window within 30 s**
- **Steps:** run the full suite (`uv run pytest`) several times. Seen once
  in about 10 full runs (2026-11-24, 22:38 UTC).
- **Expected:** the stand-in game's window is found within the fixture's
  30 s launch timeout (it normally takes about 4 s).
- **Actual:** setup of
  `test_recorder.py::test_missing_encoder_records_nothing_and_the_session_runs_on[ffmpeg won't start]`
  failed with `LaunchError: Stand-in game: no window from the game within
  30 s`. The launch is untagged, so it isn't B3's leftover. Nothing yet
  shows whether the game started slowly, exited early, or opened a window
  that never settled.
- **Evidence so far (2026-11-25):** no Application Error or hang event in
  the Windows event log for that time, and no "Captured stderr" in the
  failure, so the stand-in game didn't die with a Python traceback. More
  likely it was running with no window yet, or its window never stayed the
  pick for 3 s.
- **Diagnostics added (2026-11-25):** a launch timeout now says, before it
  ends the launch, which of its processes were running (name and PID) or
  that none were, and every visible window they owned (title, size,
  minimised). For example: `At the timeout: 2 processes running (python.exe
  12216, python.exe 14916); no visible windows`.
- **Fix:** not known yet. When it happens again, the error message in the
  test output gives the next lead.
- Split from B3 on 2026-11-25 (owner's decision): different test, different
  run, and no link to the cleanup bug found.
- **Won't fix (owner, 2026-12-07):** seen once, on 2026-11-24, in a test
  fixture's launch of the stand-in game, never in a real game's launch, and
  not again in the full-suite runs since. It doesn't stop the tester from
  running games or being shown. The launch-timeout diagnostics stay: if it
  comes back, their message gives the lead and it can be reopened.

**B3 — Test cleanup stops at a process that already exited, and leaves a stand-in game running**
- **Steps:** run the full suite (`uv run pytest`) several times. On
  2026-11-24, one run ended "209 passed, 1 error" and left a tagged
  stand-in game running (`--tag eaaeb170...`, started 21:56 UTC, about 55 s
  into that run, where the first launcher tests run).
- **Expected:** each test's cleanup ends every stand-in process it tagged.
- **Actual:** all 209 tests passed, so the error came from a fixture's
  teardown; the leftover game and its venv `python.exe` launcher were both
  still running 45 minutes later.
- **Cause:** the `tag` fixtures in `test_launcher.py` and `test_run.py`
  killed tagged processes in a bare loop. A process that exits between being
  listed and being killed (a launcher or `--via-helper` helper finishing)
  makes `psutil`'s `kill()` raise `NoSuchProcess`, which ended the loop and
  left every process after it running. Killing the venv launcher also ends
  the game under it, so both leftovers being alive means the cleanup never
  reached either. Not reproduced by timing alone (15 repeats of the first
  two launcher tests and a full run left nothing); the test makes the race
  certain with a real process that has exited, listed first.
- **Fix:** both fixtures call one helper, `tests/tagged.py`'s `end_tagged()`,
  which skips a process that's already gone, waits for the rest to exit, and
  lists again (up to 3 times) to catch a game a helper started late.

**B2 — Window capture's crop takes in a line of window border**
- **Steps:** at 150% display scaling, move the stand-in game's window
  between positions such as (100, 100) and (101, 101), and take
  `latest_content()` (found 2026-11-24 when a capture test failed).
- **Expected:** every edge pixel of the content area is the game's picture.
- **Actual:** the crop's top edge alternates between two rows with the
  window's position, because the window bounds (DWM) and the client origin
  round differently, so it sometimes includes a row of the light-grey
  title bar. Separately, the outermost row and column of the picture are
  blended with the frame, because Windows stretches a game that doesn't
  handle display scaling.
- **Fix:** trim 2 pixels off every edge of the content area (1 for the
  rounding, 1 for the blended edge).

**B1 — Launcher close tests fail now and then**
- **Steps:** run `uv run pytest` a few times (on 2026-11-24, 2 of 4 runs
  failed).
- **Expected:** after `close()`, no process tagged by the test is running.
- **Actual:** one tagged `python.exe` is sometimes listed, already
  `terminated` by the time the failure is printed. It's the venv's
  `python.exe` launcher, the stand-in game's parent, which exits a few
  milliseconds after the game. The test checks the instant `close()`
  returns. The game's own process is gone every time.
- **Fix:** the tests wait up to 5 s for tagged processes to finish
  exiting, then assert none is still running (S1.2.3 allows a game 15 s).
