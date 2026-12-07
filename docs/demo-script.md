# Demo script

A 5-minute demo of the tester, for an interview in person or on a shared
screen. It starts a live demo run of one game from the control panel and
narrates it as it happens, then shows a saved five-game report. The live
run costs about $0.21 (South of Midnight, 27 model calls, checked
2026-12-03). If there's no internet or the live run goes wrong, use
[Without a live run](#without-a-live-run) instead: it costs nothing.

F4.1 (S4.1.2) wrote the saved-runs version; Phase 4 added the live run.

## Before you start

- Start the panel and open it in the browser:
  `uv run --env-file .env python -m game_smoke_tester.panel`, then
  http://127.0.0.1:8765. South of Midnight must be in `games.toml`.
- On the panel, tick **South of Midnight** and pick **Demo**. Don't start
  it yet.
- Open two more tabs, in this order:
  1. `runs/20261130-145601/report.html`: five games, all checked against
     their videos (Phase 2 exit run).
  2. The README on GitHub, at "How it works".
- **One monitor:** the browser maximised. On a call, share the whole
  screen, not a browser tab: the game opens in its own window, in front of
  the browser.
- **Two monitors:** the game opens on the main display; put the panel on
  the other one, so the live feed sits beside the game. On a call, share
  the screen people should watch: the game's, with the panel narrated, or
  the panel's, with the game described.
- **During the run, don't click anything.** The game must stay in front to
  get the controller's input. Scrolling the panel with the mouse wheel is
  fine on two monitors (Windows scrolls a window without focusing it).
- Close everything else and mute notifications.
- **Check Gemini is answering**, a few minutes before you start (one tiny
  call, well under a cent):
  ```
  uv run --env-file .env python -c "import os; from google import genai; c = genai.Client(api_key=os.environ['GEMINI_API_KEY']); print(c.models.generate_content(model='gemini-4-hydrogen', contents='Reply OK').text)"
  ```
  It should print a short reply within a few seconds. `400 INVALID_ARGUMENT`
  means the key in `.env` is wrong. `503 UNAVAILABLE` ("high demand"), or
  no answer, means Gemini is overloaded: use
  [Without a live run](#without-a-live-run) instead (Phase 3 and 4
  retrospective: 503s cost 14 and 9 of 26 calls in the 2026-12-07 rehearsals).

## The script

| Time | Show | Say |
|---|---|---|
| 0:00 | README, "How it works" diagram | "Checking that a game runs well on a PC usually means someone sitting through it. I built an AI agent that answers it by itself. It launches a game, looks at the screen, presses buttons on a virtual Xbox controller, gets through the menus, plays, and watches for crashes, freezes and frame drops. Let me show you one live." |
| 0:30 | Panel: **Start…**, the dialog, then **Start run** | "This is its control panel. I've picked one game, South of Midnight, as a short demo run: a minute of play. Before anything starts, it shows the cost cap. A run like this costs about 20 cents." |
| 0:45 | The game comes to the front. Two monitors: the Live feed beside it | "Nobody's touching the PC now. The game came to the front by itself. Every few seconds the agent takes a screenshot and asks the model two things: what screen is this, and what should I press? Then it presses it on the virtual controller." |
| 1:15 | Two monitors: the newest step, then "Asking the model… N s" | "Each step shows up here as it happens: the screenshot, what it pressed, and why, in the model's own words, plus what the step cost. Right now it's waiting on the model; the counter is how long the call is taking." One monitor: say the same about what's on screen: "it's skipping the splash screens, now it's on the main menu, it'll pick Continue." |
| 1:45 | The game playing | "It's reached gameplay. Now it plays for a minute. It heads for the game's objectives, which the config describes in one line, and it watches the frame rate the whole time." |
| 2:50 | The game closes. Panel: "Finished", then open a step's **Model's reply** | "Done, and it closed the game itself. Here's everything it did, newest first. This is exactly what the model answered for this step: the screen type, the reasoning and the button, as JSON." |
| 3:20 | Panel: **Open report** for the new run. Play the video; click a step | "Every run ends with a report: the video of the session, with the step list lighting up as it plays. Click any step and the video jumps there, so every claim can be checked against what happened." |
| 3:50 | Saved report (tab 1): the results table, then Indiana Jones's FPS chart | "That was one game. This is a saved run of five real Game Pass games, 24 minutes, unattended, 60 cents. Four passed. Indiana Jones got a Warning: the frame rate sat under 30 for most of the session. Click the chart and you see what the game was showing at that moment." |
| 4:30 | README, "How it was built: standards, rules and guardrails" | "I built it solo with Claude Code writing the code, and much of the work went into keeping that reliable. There's a written standard: every story has acceptance criteria and tests written first, over 500 of them. There are rules the agent reads every session: it asks before it commits, and a mistake becomes a new rule. And the tool has its own guardrails: a cost cap, the controller always unplugged, and a panel that only this PC can reach." |
| 5:00 | | End. Questions. |

The run's timing varies by a minute either way: South of Midnight reached
gameplay 46 s into its session and played 63 s on 2026-12-03. If it's
quicker, show the saved report sooner; if slower, say more over the feed.

## If something goes wrong

- **The game doesn't come to the front:** the feed says "The game isn't in
  front: click its window". Click the game once; the run carries on.
- **The run is stuck in a menu, or a sign-in or update screen comes up:**
  say "this is what it reports as a failure", let it run to the 5-minute
  menu timeout or press **Stop**, then go to the saved report.
- **The run won't start, or the model calls fail** (no internet, a bad
  key): the panel says why. Press **Stop** if it's going, and switch to
  [Without a live run](#without-a-live-run) from 0:45.
- **Gemini is overloaded mid-run:** steps show "model call failed: 503
  UNAVAILABLE", and on the 4th the run stops itself: "gemini-4-hydrogen is
  unavailable" (S1.9.2). Say "the model's service is busy; the tester
  stops rather than play blind", and switch to
  [Without a live run](#without-a-live-run) from 0:45.
- **A video doesn't play:** say "the video is in the run folder", and show
  the step list and screenshots instead.
- **A click lands a second or two late:** that's the known video-lag issue
  (B5) under heavy GPU load. Say so; the report flags it.
- **Short on time:** skip the saved report (3:50-4:30).

## Without a live run

The saved-runs version: no model calls, costs nothing. Open
`runs/20261130-180552/report.html` (Silksong, with Hornet's ledge jumps,
F1.10) as a second report tab.

| Time | Show | Say |
|---|---|---|
| 0:00 | README, "How it works" diagram | "Checking that a game runs well on a PC usually means someone sitting through it. I built an AI agent that answers it by itself. It launches a game, looks at the screen, presses buttons on a virtual Xbox controller, gets through the menus, plays for 3 minutes, and watches for crashes, freezes and frame drops." |
| 0:45 | Report 1, the results table | "This is one run: five real Game Pass games, 24 minutes, nobody touching the PC. It cost 60 cents. Four passed. Indiana Jones got a Warning; I'll come back to that." |
| 1:15 | South of Midnight: play the video from the start, and let the step list follow | "On the right is every decision the agent made, lighting up as the video plays. Here it reads 'B to skip' off the cutscene. At 0:42 it says 'Continue is highlighted, press A'. At 0:55: 'We have reached gameplay! Objective is: Find Mementos to pack.'" |
| 2:00 | Click the step at about 2:40 ("The prompt 'Y Inspect' has appeared") | "During play it goes for the game's objectives: it walked over to the white marker, waited for the prompt, and pressed Y. Nobody scripted that. The config just says what objectives look like in this game." |
| 2:30 | Report 2 (Silksong): click the step at 0:50, then the one at 2:53 | "A 2D platformer is harder. At 0:50 it runs left and holds A for a higher jump onto the ledge. At 2:53 it plans two moves in one reply: jump straight up, then steer left onto the mossy ledge." |
| 3:15 | Report 1, Indiana Jones: the verdict line, then click "frame drop at 0:57" in Issues | "Now the Warning. Indiana Jones is in the list as a GPU stress test. The issue list says the frame rate dropped at 0:57 and stayed down. Clicking it takes the video right there." |
| 3:45 | Indiana Jones FPS chart: click a point on the line | "This is the frame rate over the session. The dashed line is 30 FPS, and it sat under it, about 25 on average. You can click anywhere on the chart to see what the game was showing at that moment. So the Warning is right, and you can check it in seconds." |
| 4:15 | README, "What it costs" | "Cost: one model call per step, a step every 4 seconds or so. That run used an older model, at 12 cents a game. The current one replies about 3 times faster, so it takes more steps: about 35 to 40 cents a game. A cost cap per run means it can never run up a bill." |
| 4:35 | README, "How it was built: standards, rules and guardrails" | "I built it solo with Claude Code writing the code, and much of the work went into keeping that reliable. There's a written standard: every story has acceptance criteria and tests written first, over 500 of them. There are rules the agent reads every session: it asks before it commits, and a mistake becomes a new rule. And the tool has its own guardrails: a cost cap, and the controller always unplugged. There's also a control panel to start runs and watch the agent's steps live." |
| 5:00 | | End. Questions. |

If something goes wrong here: a video that won't play or a late click, as
above. Short on time: skip Silksong (2:30-3:15).
