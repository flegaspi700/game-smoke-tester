# Session log

A handoff note at the end of every working session, so the next one can
pick up without rereading everything. Newest first. Entry format: the
standard's `sessions.md`.

---

## 2026-11-24 — F1.5 run command designed and built; S1.5.3 found

**Worked on:** F1.5 (S1.5.1, S1.5.2; S1.5.3 added)
**Time spent:** 0.6h (estimated from timestamps, after the previous entry)
**Changed:**
- F1.5 design (PR #12): run folder per run (`runs/<time>/` with `tester.log` and `<n>-<slug>/` per game), exit codes 0 / 1 / 130, a fake model injected into `main()` for e2e tests. The video and report expectations moved from F1.5 to new criteria S3.1.1 AC4 and S3.2.2 AC4.
- F1.5 build (PR #13): `run.py` and `__main__.py` (`uv run --env-file .env python -m game_smoke_tester games.toml`). Config and key checked before anything is created; logging to console and `tester.log` with the key redacted; `stopped by user` / `tester error` / `didn't launch` outcomes with the same cleanup; `launch()` ends what it started if interrupted; forced closes logged. The agent's manual entry point removed. `games.toml` git-ignored.
- Manual checks: full run on South of Midnight (exit 0, played, $0.107); real Ctrl+C from a PowerShell terminal (clean stop). South of Midnight ignores the close request mid-game, so it's always ended after 15 s.
- New S1.5.3 (Ready, needs a design addition): Ctrl+C on a `!` command in Claude Code killed the tester outright, which left the game running; the ViGEm pad is dropped by the driver when the process dies.

**Stopped at:** On `main` at 5a037b1, clean; PRs #12 and #13 merged, no branches left. 170 tests pass. Phase 1 still needs F2.1 (watchdogs), F2.2 (FPS), F3.1 (video), F3.2 (report), S1.4.6 and S1.5.3; F2.1, F2.2, F3.1 and F3.2 have no design yet.
**Next step:** Start a session from `D:\Projects\Games\game-smoke-tester` and run `/design F3.1` (video recording: S3.1.1 AC1-AC4). Settle the video encoder first (ffmpeg isn't installed; it's an outside program, so the owner decides how it's installed), and whether video comes from the existing `windows-capture` frames or ffmpeg's own screen capture. NFR3 (no more than 10% FPS cost) applies.
**Open questions:**
- Monthly budget and a Google AI Studio spend alert (NFR1); `docs/budget.md` is still blank.
- The Phase 2 demo needs `cost_cap_usd` above the $2 default.
- When to build S1.4.6 (play with purpose) and S1.5.3 (tester killed).

## 2026-11-24 — Controller spike passed; stack chosen; F1.2, F1.3 and F1.4 built

**Worked on:** S1.1.1, /stack, F1.2 (S1.2.1-S1.2.3), F1.3 (S1.3.1-S1.3.2), B1, F1.4 (S1.4.1-S1.4.5; S1.4.6 added)
**Time spent:** 4.5h (estimated from the session's timestamps)
**Changed:**
- S1.1.1 spike (PR #3): the virtual controller drives South of Midnight (A, B, stick, D-pad; focus not needed; gone after Ctrl+C). AC2 narrowed to one game (owner). Lessons logged: first plug-in can fail, unplug takes time, unplugging mid-game prompts "reconnect controller".
- Stack (PR #4): Python 3.14 with uv; ruff, pytest, pytest-cov, pip-audit; `windows-capture`. `AGENTS.md` commands, naming and layout filled in.
- F1.2 launch and close (PRs #5 design, #6): TOML config (`config.py`, `games.example.toml`); `launcher.py` launches Game Pass app IDs via `explorer shell:AppsFolder` and finds the game by exe name, tracks commands with a Windows job object (design change), finds the main window, closes with WM_CLOSE then forces after 15 s. Stand-in game (`tests/stand_in_game.py`, pygame-ce).
- F1.3 virtual controller (PRs #7 design, #8): `controller.py` (Action, check_action, Controller with plug-in retries, release and unplug however it ends, demo). `xinput_index` removed: ViGEm reports the wrong slot with two pads (design change). Tests find the pad by a trigger marker.
- B1 (in PR #8): flaky launcher close tests (the venv's python.exe launcher still exiting); tests now wait up to 5 s.
- F1.4 vision agent (PRs #9 design, #10): `capture.py`, `vision.py` (gemini-3.8-flash via google-genai, prepaid; decided over Claude since a subscription has no API access), `run_log.py` (moved from S3.1.2 to S1.4.5), `agent.py` (loop, Budget, StopSignal, manual entry point). Real run on South of Midnight: gameplay after 139 s, played 185 s, 57 steps, $0.187 at the cap's prices. Real-model test passed.
- New S1.4.6 Play with purpose, from the owner's observations: the agent wandered after its first interaction and ignored objective indicators.
- `.env` holds `GEMINI_API_KEY` (git-ignored); paid commands use `uv run --env-file .env ...`; tests marked `costs_money` run only on demand.

**Stopped at:** On `main` at b99d25b, clean; all PRs (#3-#10) merged. 159 tests pass (plus 1 `costs_money`, passed). The remote branch `feature/F1.4-vision-agent` still exists (the agent isn't allowed to delete remote branches unasked). Phase 1 still needs F1.5 (run command), F2.1 (crash and hang watchdogs), F2.2 (frame rate), F3.1 (video), F3.2 (report) and S1.4.6. None of those features has a design yet.
**Next step:** Start a session from `D:\Projects\Games\game-smoke-tester`, delete the remote branch (`git push origin --delete feature/F1.4-vision-agent`), then run `/design F1.5` (the run command: run folder, controller plugged in once per run, launch, agent, close, cleanup on Ctrl+C or errors, the missing-key check of S1.5.1 AC3). The F1.4 manual entry point in `agent.py` is the starting point it replaces.
**Open questions:**
- Budget: `docs/budget.md` is still blank, and NFR1 asks for a spend alert at the provider (Google AI Studio) at or below a monthly budget. What monthly budget?
- Phase 2 demo: at about $0.80 a game from 1 January 2027, a 5-game run needs `cost_cap_usd` above the $2 default.
- When to build S1.4.6 (play with purpose): after F1.5, or before the first demo recording?

## 2026-11-24 — Chose this project as the priority; CLAUDE.md and installer notes

**Worked on:** S1.1.1 (setup only), project priorities
**Time spent:** 0.5h
**Changed:**
- Priorities: compared `game-ai-harness`, `game-studio` and this project. The owner chose to prioritise this one (after making the finished harness showable): it's the easiest to demo, and the controller spike is a cheap go/no-go. If the spike fails, `game-studio` moves up instead.
- `CLAUDE.md` — new, one line `@AGENTS.md`, so Claude Code sessions load the project rules (same setup as the harness and studio repos).
- `AGENTS.md` — the Project-specific notes placeholder replaced with the installer rule from the 2026-11-23 driver incident and the `VGAMEPAD_SKIP_VIGEMBUS_INSTALL=true` install note. Before this, the rule lived only in `docs/decisions.md`.
- Both committed and pushed on `feature/S1.1.1-controller-spike` (`a96de44`).

**Stopped at:** On `feature/S1.1.1-controller-spike`, pushed. The 2026-11-23 work is in the `99b9887` wip commit. `vgamepad` is still not installed and the spike script has never been run. No PR yet.
**Next step:** Start a session from `D:\Projects\Games\game-smoke-tester`. With the owner's go-ahead, create a venv in the scratch folder, install `vgamepad==0.2.0` with `VGAMEPAD_SKIP_VIGEMBUS_INSTALL=true` (watch for msiexec), run `python spikes/S1.1.1-controller/spike_controller.py check`, then `menu` with South of Midnight at its title screen, then the second game. Record S1.1.1 AC1-AC3 in `docs/manual-tests.md`.
**Open questions:**
- Go-ahead to install `vgamepad`.
- Second spike game: Hollow Knight: Silksong (suggested), Path of Exile 2 (online-only with anti-cheat, not on Game Pass), or South of Midnight alone for now.

---

## 2026-11-23 — Breakdown, architecture draft, controller spike started

**Worked on:** Breakdown (phases 1-2), architecture draft, S1.1.1
**Time spent:** 1h
**Changed:**
- `docs/requirements.md` — two phases, E1-E3, F1.1-F3.3, 27 stories with tagged criteria, NFR1-NFR5 (PR #1, merged). On the spike branch: stories set to Ready (they have criteria; the breakdown wrongly left them as Backlog), S1.1.1 In progress, Phase 1 Active.
- `docs/architecture.md` — planned system context, components and per-game session state diagrams (PR #2, merged).
- `docs/decisions.md` — ViGEmBus 1.22.0 + `vgamepad` 0.2.0 chosen for the virtual controller, with the driver-install incident and the rule that came out of it (spike branch, uncommitted).
- `spikes/S1.1.1-controller/spike_controller.py` — spike script: `check` reads the pad back through XInput; `menu` presses a menu sequence after a 10 s countdown (spike branch, uncommitted, never run).
- `portfolio.json` — progress: 0 of 27 stories done, 0 open bugs.
- PC: ViGEmBus 1.22.0 installed by the owner (driver 1.21.442.0, in Apps & Features), after the agent's `pip download vgamepad` started the bundled 1.17 installer unasked and it was stopped partway.

**Stopped at:** On `feature/S1.1.1-controller-spike`. The decision entry, the spike script, the status updates and the portfolio counts are uncommitted. `vgamepad` is not installed: the owner said to hold off. Nothing has been run against a game yet.
**Next step:** With the owner's go-ahead, create a venv in the scratch folder, install `vgamepad==0.2.0` with `VGAMEPAD_SKIP_VIGEMBUS_INSTALL=true` (watch for msiexec), run `python spikes/S1.1.1-controller/spike_controller.py check`, then run `menu` with South of Midnight at its title screen, then with the second game. Record S1.1.1 AC1-AC3 in `docs/manual-tests.md`.
**Open questions:**
- Second spike game: the owner picked Path of Exile 2, but it's online-only (account and anti-cheat risk) and not installed through Game Pass, which conflicts with the vision's constraints. Suggested Hollow Knight: Silksong instead. Waiting on the owner.
- Go-ahead to install `vgamepad`.

---
