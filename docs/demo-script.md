# Demo script

A 5-minute demo of the tester from saved runs, for an interview in person
or on a shared screen. It needs no model calls and costs nothing.
F4.1 (S4.1.2) wrote it; Phase 4 adds a live run from the control panel.

## Before you start

- Open these two reports in browser tabs, in this order:
  1. `runs/20261130-145601/report.html`: five games, all checked against
     their videos (Phase 2 exit run).
  2. `runs/20261130-180552/report.html`: Silksong, with Hornet's ledge
     jumps (F1.10).
- Open the README on GitHub in a third tab, at "How it works".
- Close everything else, mute notifications, and set the browser zoom so
  the video and the step list both fit.

## The script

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
| 4:35 | README, "How it was built: standards, rules and guardrails" | "I built it solo with Claude Code writing the code, and much of the work went into keeping that reliable. There's a written standard: every story has acceptance criteria and tests written first, 454 of them. There are rules the agent reads every session: it asks before it commits, and a mistake becomes a new rule. And the tool has its own guardrails: a cost cap, and the controller always unplugged. Next is a control panel to start runs and watch the agent's steps live." |
| 5:00 | | End. Questions. |

## If something goes wrong

- **A video doesn't play:** say "the video is in the run folder", and show
  the step list and screenshots instead.
- **A click lands a second or two late:** that's the known video-lag issue
  (B5) under heavy GPU load. Say so; the report flags it.
- **Short on time:** skip Silksong (2:30-3:15).
