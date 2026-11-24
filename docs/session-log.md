# Session log

A handoff note at the end of every working session, so the next one can
pick up without rereading everything. Newest first. Entry format: the
standard's `sessions.md`.

---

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
