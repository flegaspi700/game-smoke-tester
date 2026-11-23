# Requirements

What this project builds, and how you know each piece is done. Format and
rules: the standard's `requirements.md`.

## Vision

Game Smoke Tester answers "does this game run well on my PC?" without a
person sitting through it. Point it at installed PC Game Pass games. For
each one, it launches the game, uses a vision model and a virtual Xbox
controller to get from the title screen into gameplay, and plays for a few
minutes. It records video of the whole session and measures frame rate and
stutter. It also watches for crashes, freezes, black screens and "not
responding" windows. Each run ends in a report: a results table across
games, plus per-game video showing what the agent saw and why it pressed
what it pressed. It's for the owner first, as a proof of concept to demo in
interviews. Success: a live or recorded demo where it tests 3 to 5 real
games unattended and the report is right about each one.

**Non-goals:** playing well or finishing games; online or multiplayer
games; finding bugs in game code; Remote Play, Cloud Gaming and consoles;
games outside PC Game Pass (for now); reusing code from the old
`game-ai-harness` (ideas carry over, code doesn't).

**Constraints:** Windows 11, this PC only. Single-player and offline games
only (virtual input can trip anti-cheat and risk the account). Games come
from the owner's own PC Game Pass library. Vision model API calls cost
money, so each run needs a cost cap. Solo, vibe-coded with Claude Code. No
code taken from a previous employer.

## Phases

| Phase | Goal | Exit criteria | Status | Started | Finished |
|---|---|---|---|---|---|
| 1 - Proof of concept | Smoke-test one real game start to finish, then 3 to 5 | One command runs the agent on 3 to 5 installed games unattended and produces a report (table, per-game video, issues, FPS). It reaches gameplay in most of them, and every claim in the report matches the video. | Planned | | |

## Epics, features and stories

None yet. `/breakdown` writes them here.

## Non-functional requirements

| ID | Category | Requirement (measurable) | How verified | Status |
|---|---|---|---|---|

## Bugs

| ID | Title | Found in | Severity | Status | Test |
|---|---|---|---|---|---|
