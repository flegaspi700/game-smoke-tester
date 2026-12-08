# Session log

A handoff note at the end of every working session, so the next one can
pick up without rereading everything. Newest first. Entry format: the
standard's `sessions.md`.

---

## 2026-12-08 — B9 closed as won't fix; F5.4 design started and paused

**Worked on:** B9, F5.4 (design, not written)
**Time spent:** 0.3h (owner's estimate: about 09:00 to 09:20 EST)
**Changed:**
- PR #87, merged: B9 (all four XInput slots fill with synthetic gamepads during long test runs) closed as won't fix (owner). It was only seen in the test suite, where the S1.6.2 AC2 test already works around it, and in the 2026-11-26 five-game run games 2-5 still responded to the pad. The likely cause, the Xbox app's synthetic gamepad bus, is outside the tester. Reopen it if a game in a real run stops responding to the pad.
- `/design F5.4` started, then paused by the owner before any questions were answered. Nothing written: no design file, no decision, no branch.
- `portfolio.json`: progress refreshed: 55 of 58 stories, 0 open bugs, as of today.

**Found for F5.4 (read-only checks on this PC):**
- Windows can tell games from other apps: 10 of the 192 Start apps have a `MicrosoftGame.config` in their install folder, all five of the owner's games among them. S5.4.1 AC1 says Windows doesn't say which apps are games; that's worth rewording.
- The exe name can be read: South of Midnight's `MicrosoftGame.config` lists `Midnight\Binaries\WinGDK\SouthOfMidnight.exe` under `ExecutableList`, matching its `process` in `games.toml`. Its install folder under `C:\Program Files\WindowsApps` was readable (`Get-AppxPackage` gives it). That's the "revisit if" option in the 2026-11-24 launch decision.
- Nothing writes `games.toml` today: `config.py` reads it with `tomllib`, which can't write. Keeping the owner's comments (S5.4.2 AC1) is the design's main choice.

**Stopped at:** `main` at 86e9748, everything merged. This entry and `portfolio.json` are on `docs/session-log-2026-12-08`, uncommitted. No open bugs; F5.4 (3 stories) is the only backlog item, and its design isn't written.
**Next step:** decide what follows Phase 4: present the demo as it is (run the Gemini check in `docs/demo-script.md` first), or `/design F5.4`, starting from the four questions below.

**Open questions:**
- F5.4's design: how to write `games.toml` (the `tomlkit` dependency, editing the text by hand, or a separate panel file); list only games (`MicrosoftGame.config`, with a "show all apps" switch) or all Start apps; the online check (a tick box saved as `online = true` with S5.2.1 AC5 back, the full Gemini search check with its cost, or left out); which fields the add-a-game form has.
- Still open from before: is the owner's South of Midnight save the original? Turn off the NVIDIA overlay before demo runs?

---

## 2026-12-07 — Report: Phases 3 and 4 closed, retrospective

**Worked on:** /report for Phases 3 and 4
**Time spent:** 0.1h (part of today's session, about 10:30 to 10:45 EST)
**Changed:**
- `portfolio.json`: health green ("all four phases done; can be shown live from the panel"), lifecycle active, phase 4 "Control panel" (all four done), progress 55 of 58 stories and 1 open bug, no next milestone, budget December $0.46 of $15 and 7.5h for Phases 3 and 4 (no estimate), `updated` today. Risks: B5's video lag dropped (won't fix); Gemini timeouts replaced by "Gemini overloaded (503s) during a live demo" (medium); objectives and spend stay low. No blockers or call-outs. Program "Games" unchanged.
- `docs/budget.md`: November's final figure (about $5.60) and December so far ($0.46).
- After the report, PR #85: `docs/demo-script.md` gets the retrospective's first change, a one-call Gemini check in "Before you start" (a short reply: go; 400: bad key; 503 or no answer: use the saved runs), and what to do when a run stops on the 4th 503 mid-demo. Tested with a fake key only.

**Phases 3 and 4 in numbers:** 16 stories since the Phase 2 report (F1.8, F1.9, F1.10, F4.1, F5.1-F5.3), 7.5h over four sessions (2.7 + 3.0 + 0.4 + 1.4), the two phases side by side and with no time estimates. Phase 3 ended on its planned date (2026-12-07) with its exit run waived; Phase 4 two weeks before its planned end (about 2026-12-21). About $2.07 of model spend (November's $1.61 after the Phase 2 report, December's $0.46).

**Retrospective (owner agreed):**
- **Went well:** the control panel and the live demo, two weeks early; cheap offline replays chose the model and fixed Silksong's moves for cents before paid runs.
- **Didn't go well:** Phase 3's exit run was never done (waived); Gemini's 503s hit the live demo runs; B4 and B5 were closed rather than fixed.
- **Change for the next phase:** before a live demo, check Gemini is answering, or plan to use the saved runs; give each phase a time estimate, so hours can be compared at the end.

**Stopped at:** `main` at df65599, everything merged (PRs #84, #85); only `main` is left, local and remote.
**Next step:** decide what follows Phase 4: present the demo as it is, the backlog (F5.4, B9), or a Phase 5 with `/breakdown` (with a time estimate). Before a live demo, run the Gemini check in `docs/demo-script.md`.
**Open questions:**
- Still open from before: is the owner's South of Midnight save the original? Turn off the NVIDIA overlay before demo runs?

---

## 2026-12-07 — Phases 3 and 4 done; S1.9.2 stops a run when Gemini is overloaded

**Worked on:** the Phase 4 exit run (owner), S1.9.2 (new), B5, B4, closing Phases 3 and 4
**Time spent:** 1.4h (from the session's timestamps: about 09:05 to 10:30 EST)
**Changed:**
- PR #76: the demo recording dropped (owner): S4.1.2 AC2 struck out, the recording out of Phase 3's and Phase 4's exit criteria.
- PR #77: Phase 4 exit run results in `docs/manual-tests.md` (the exit run, F5.1, F5.2, F5.3, S4.1.2): three South of Midnight demo runs from the panel, $0.245 (`runs/20261207-092430/`, `-092847/`, `-093418/`). All passed; S4.1.2 AC1 ticked. F5.1 step 3 reworded: the report's video plays when Play is pressed, it doesn't start by itself (by design). Runs 2 and 3 lost 14 and 9 of 26 calls to Gemini 503s ("high demand"); run 2 ended as an agent error.
- PR #78, S1.9.2 (F1.9, added by the owner from that): the run's 4th 503 (not necessarily in a row, counted in `Budget`) ends the game as an agent error naming the model, and the games after it are "skipped: model unavailable". The 3-in-a-row message names the model too ("3 model calls failed in a row (gemini-4-hydrogen); …"). The owner chose stopping over retrying. 12 new tests; `pads_back_to` moved to `tests/run_helpers.py`. F1.4 design and architecture updated.
- PR #79: Phase 4 Done (2026-12-07).
- PR #80: B5 (video lag) closed as won't fix (owner), decision logged (2026-12-07, B5 won't fix): only South of Midnight lags, and each stretch is already in the report. CPU encoding and timestamps were offered and not taken.
- PR #81: B4 (flaky stand-in window) closed as won't fix (owner): seen once, in a test, never since.
- PR #82: Phase 3 Done without its exit run (owner: "what's built is enough to show"). Met: Silksong's ledge (S1.10.4's run) and the demo (this morning's rehearsal, counted by the owner). Waived: the fresh five-game run and the 2-lost-steps limit.
- All merged branches deleted, local and remote; only `main` is left.
- Spent this session: $0.245 (December so far: $0.458).
- `portfolio.json`: progress refreshed: 55 of 58 stories, 1 open bug (B9), as of today.

**Stopped at:** `main` at a6b0342, everything merged. This entry and `portfolio.json` are on `docs/session-log-2026-12-07`, uncommitted. Last full suite (S1.9.2): 532 passed, 1 deselected. All four phases are Done; F5.4 (3 stories) and B9 are in the backlog.
**Next step:** `/report` with the owner to bring `portfolio.json` up to date: phase (all four done; the current-phase field still says 3), health and its reason, risks (B5's is closed; the Gemini timeout risk is now 503s, handled by S1.9.2), the passed milestone (Phase 3, 2026-12-07) and the December budget. Then decide what's next: present the demo as is, pick up F5.4 or B9, or plan a Phase 5 with `/breakdown`.

**Open questions:**
- What comes after Phase 4: a new phase, the backlog (F5.4, B9), or stop here and present?
- Still open from before: is the owner's South of Midnight save the original? Turn off the NVIDIA overlay before demo runs?

---

## 2026-12-04 — Phase 4 exit run written down

**Worked on:** Phase 4's exit run (planning only; no stories)
**Time spent:** 0.4h (from the session's timestamps: about 16:25 to 16:50 UTC)
**Changed:**
- PR #73 merged: the 2026-12-03 session log and `portfolio.json`.
- `docs/manual-tests.md` (PR #74, merged): a "Phase 4 exit run" section, one pass over Phase 4's exit criteria from the panel in the cheapest order: the free page checks (F5.1, F5.2), a demo run stopped by hand for Stop and the live feed (F5.3), then the demo script rehearsed on one monitor and on two. It points to the F5.x and S4.1.2 steps rather than copying them. About $0.50. The owner doesn't want to record the demo, so the recording (S4.1.2 AC2) stays with S4.1.2 and isn't part of this run.
- No money spent. `portfolio.json`: counts unchanged (54 of 57 stories, 3 open bugs), `as_of` today.

**Stopped at:** `main` at e5aea84, everything merged. This entry is on `docs/session-log-2026-12-04`, uncommitted. No code changed; the last full suite is still 520 passed, 1 deselected (F5.3). Branches `docs/session-log-2026-12-03` and `docs/phase-4-exit-run` are merged (rebase) but not deleted.
**Next step:**
1. The owner runs "Phase 4 exit run" in `docs/manual-tests.md` (about $0.50) and reports what they saw; record the results there and in the F5.1, F5.2, F5.3 and S4.1.2 sections, and tick S4.1.2 AC1 if it passes. Then `/report` to close Phase 4.
2. Meanwhile, without the owner's testing: `/fix-bug B5` (video lag; give 2-3 options for the rest of the fix, CPU encoding then per-frame timestamps), then `/fix-bug B4`, then the Phase 3 exit run (about $2).

**Open questions:**
- The recording: the owner doesn't need one. Drop it from S4.1.2 AC2 and the Phase 3 and Phase 4 exit criteria (logged as the owner's change), or keep it for later?
- Still open: should `portfolio.json` report Phase 3 (milestone 2026-12-07) or Phase 4? Is the owner's South of Midnight save the original? Turn off the NVIDIA overlay before demo runs?

---

## 2026-12-03 — Showable: README, demo script and the control panel (F4.1, F5.1-F5.3)

**Worked on:** F4.1 (S4.1.1, S4.1.2), F5.1 design, the Phase 4 run: F5.1 (S5.1.1, S5.1.2), F5.2 (S5.2.1, S5.2.2), F5.3 (S5.3.1, S5.3.2), then the demo script for the panel
**Time spent:** 3.0h (from the session's timestamps: about 10:27 to 13:28)
**Changed:**
- README (PR #66): rewritten to be understood in a few minutes. It opens with the why (a proof of concept of something like what was built at Xbox), then how it works, what you get, what it costs, the limits, and "How it was built: standards, rules and guardrails". `docs/demo-script.md`: a 5-minute script from the saved runs.
- F4.1 Done at the owner's say-so (PR #67), without the rehearsal and recording (S4.1.2 AC1, AC2); they move to Phase 4's exit. Phase 4 started while Phase 3 is still open; F5.4 (add and remove games, the online check) moved to the backlog, with S5.2.1 AC5 (owner).
- F5.1 design approved (PR #68): FastAPI 0.165.0 and uvicorn 0.55.0 (decision logged), polling once a second, the run as its own process.
- F5.1 (PR #69): `python -m game_smoke_tester.panel` on 127.0.0.1:8765, the game list with each game's last result, and past runs with their reports.
- F5.2 (PR #70): Start (normal or a 1-minute demo, after confirming the cost cap) and Stop (a stop file; the run ends as on Ctrl+C). The run command gains `--game`, `--play-min`, `--stop-file` and `--runs-dir`. Host and Origin checks on the panel. `launcher.bring_to_front()` puts the game in front (S5.2.2). Owner's manual check: South of Midnight, started from the panel, came to the front and played with no click (`runs/20261203-123956/`, $0.213). That answers the Phase 2 question about needing a click.
- F5.3 (PR #71): the live feed. `/api/run/live?after=N` gives the run's entries: each step's screenshot, action, reason and cost, plus issues, notes and results. The page shows "Asking the model… N s" during a call and each step's reply as text. The run log gains `call` lines and the step's `reply` (at most 4,000 characters, the key replaced).
- Demo script for the panel (PR #72): it opens with a live South of Midnight demo run from the panel, with setup for one and two monitors and what to do if it goes wrong. The saved-runs version is kept as the fallback.
- Spent this session: $0.213, the one South of Midnight demo run (December so far).
- `portfolio.json`: 54 of 57 stories, 3 open bugs (B4, B5, B9).

**Stopped at:** `main` at 9679f24, everything merged. This entry and `portfolio.json` are on `docs/session-log-2026-12-03`, uncommitted. Last full suite (F5.3, now on main): 520 passed, 1 deselected. Phase 3 and Phase 4 are both Active; every Phase 4 story is Done, but its exit criteria need the owner (below).
**Next step:**
1. Rehearse and record the demo from `docs/demo-script.md`: a live South of Midnight demo run from the panel, on one monitor and on two (about $0.21 a run). This is the Phase 4 exit run, covering S4.1.2 AC1 and AC2.
2. During it, do the browser checks in `docs/manual-tests.md` (F5.1, F5.2 and F5.3) and record the results.
3. Then close Phase 4 with `/report`.
4. After that, `/fix-bug B5`, `/fix-bug B4` and the Phase 3 exit run (about $2).

**Open questions:**
- `portfolio.json` still says phase 3 "Demo-polished" with Phase 3's milestone (2026-12-07), while Phase 4 is under way too. Which should it report? (For `/report`.)
- Still open from before: is the owner's South of Midnight save the original? Turn off the NVIDIA overlay before demo recordings?

---

## 2026-11-30 — Phases 3 and 4 planned; F1.8, F1.9 and F1.10 done (Gemini 4 Hydrogen, retries, jumping onto ledges)

**Worked on:** /breakdown (Phases 3 and 4), S1.8.1, S1.8.2, F1.9 (S1.9.1), F1.10 design and S1.10.1-S1.10.4
**Time spent:** 2.7h (estimated: about 15:47 to 18:26)
**Changed:**
- Breakdown (PR #59): Phase 3 "Demo-polished" (planned end 2026-12-07): the model choice, fewer lost steps, combined actions and move plans, B5 and B4, the demo package (new epic E4). Phase 4 "Control panel" (about 2026-12-21, new epic E5): a page on 127.0.0.1 to list, add and remove games (with an online check: Gemini search, then local signs, then the owner), start runs (a short demo run), and watch the live feed. Vision sentence added. 57 stories.
- S1.8.1 (PR #60): 20 saved frames on `gemini-3.8-flash`, `gemini-3.5-flash-lite` and `gemini-4-hydrogen` ($0.21); `gemini-nano-banana-2.1` tried too: an image model, no text replies. Owner chose Hydrogen (median 2.8 s against 8.3 s, as good or better); decision logged. S4.1.1 AC3 added: the README explains the cost (measured: 33 calls, $0.12 a game on 3.8 Flash).
- S1.8.2 (PR #61): the agent uses Hydrogen. Its first real run followed the instructions' old "start a new game" and started one in South of Midnight; the reach-gameplay instruction now says Continue, Resume or Load first (AC3, owner). Repeat run chose Continue: 61 calls, $0.327 a game, no failed calls. Cost cap $3 in the games config (owner).
- F1.9 (PR #62): a timed-out call is retried once, unless the cap is reached; the step line notes "retried". Acceptance test first.
- F1.10: design approved (PR #63; a `move` kind, plans as `action` + up to 2 `then`, play only; decision logged; three criteria made exact or added). Built (PR #64): `move` read back on the real pad; plans with stop and play-time checks; run log and report. The replays showed the model leaving out a move's button until the reply schema gave each kind its own shape with its fields required (9 of 9 usable after). Real Silksong run ($0.403): Hornet jumped onto the upper ledge with a move at 50 s and onto a mossy ledge with a plan at 174 s; owner checked the video.
- Spent since the Phase 2 report: about $1.61 (model comparison $0.21, Nano Banana probes $0.05, two South of Midnight runs on Hydrogen $0.74, three Silksong replays and a probe $0.21, the Silksong run $0.40); November about $5.60 in all (the earlier $3.99 at 2027 prices, plus this). `portfolio.json`: Phase 3, 46 of 57 stories, 3 open bugs.

**Stopped at:** `main` at cc42314, everything merged; this entry on `docs/session-log-2026-11-30-evening`, uncommitted. Last full suite (F1.10 branch, now on main): 454 passed, 1 deselected.
**Next step:** `/fix-bug B5` (video lag under heavy GPU load: the CPU-encoding idea in its entry, likely a decision), then `/fix-bug B4`, then `/story F4.1` (README with the "What it costs" section, demo script, recording), then the Phase 3 exit run (five games on Hydrogen, about $1.65-2.05 within the $3 cap).
**Open questions:**
- Is the owner's South of Midnight save the original, or the new game's from S1.8.2's first run? (Asked, not answered.)
- `/report` for Phase 3 when it closes: Hydrogen's cost a game ($0.33-0.41) against the $15 monthly budget (November about $5.60 so far).
- Still open from before: turn off the NVIDIA overlay before demo recordings?

---

## 2026-11-30 — Phase 2 closed: exit run passed, retrospective and report

**Worked on:** B12, B13, B14, play hints, the Phase 2 exit run (three runs), end-of-phase checks, /report
**Time spent:** 3.75h this afternoon (about 12:00 to 15:45, owner). Phase 2 in total: about 11.2h (2026-11-25 to 30: 0.9 + 1.8 + 2.5 + 2.25 + 3.75); no estimate to compare with.
**Changed:**
- B12 (PR #52): the PresentMon tests missed frames only while the owner used the PC heavily; idle, 30 of 30 and a full suite passed. Closed as not a bug; the stand-in's `--frame-log` diagnostic added; `AGENTS.md`: leave the PC alone during the full suite.
- Play hints (PRs #53, #55): Silksong, Hi-Fi RUSH, Vampire Survivors and Indiana Jones, from the F1.6 run and the owner's notes (Silksong, Vampire Survivors). Silksong's later names the broken cage and attacks once. The owner's `games.toml` has all five.
- Exit run 1 (`runs/20261130-130629/`, $0.436): Fail, Silksong's false freezes. B13 (PR #54): a freeze is now under 0.1% of the picture changing, not 1% (decision; S2.3.1 AC1 changed). The same PR fixed the example-config test PR #53 had broken.
- Exit run 2 (`runs/20261130-140319/`, $0.472): Fail, a false freeze on Vampire Survivors' Game Over screen after a timed-out call. B14 (PR #56): a failed model call keeps the last screen type.
- Exit run 3 (`runs/20261130-145601/`, $0.598): Pass; the owner checked the report against the videos. End-of-phase checks (PR #57): coverage 94%; NFR1-NFR5 met (NFR3: 3.0%, the picture watch included); security reviewed; November $3.99 of $15. Phase 2 Done 2026-11-30.
- `portfolio.json`: health green, lifecycle active, Phase 2 done, no next milestone yet; risks below.

**Retrospective (owner agreed):**
- **Went well:** every Phase 2 story built and the phase closed two days early; offline replays caught problems for cents before paid runs; the owner's play notes made the hints better.
- **Didn't go well:** the exit run took three tries: two false-freeze bugs (B13, B14) showed only on real games; a config-only PR (#53) broke a test because the suite wasn't run; running tests while the PC was busy cost time on B12.
- **Change for the next phase:** run the full suite for every PR, config changes included; check a new watchdog rule against saved real-game videos before relying on it; leave the PC alone during test runs (already in `AGENTS.md`).

**Risks reported:** video lags under heavy GPU load (B5, medium); the agent doesn't reach objectives (lowered to low: F1.7 and the hints are built and every game played); spend with 3-5 games a run (low); Gemini timeouts slow the agent (new, low). No blockers or call-outs.

**Stopped at:** `main` at 789d831 with Phase 2 done; this entry and `portfolio.json` on `docs/phase-2-report`, uncommitted.
**Next step:** Plan Phase 3 with `/breakdown` when the owner is ready. Candidates from this phase: a model comparison (replay saved frames through a newer Gemini model), steering in the air for Silksong (combined or short move plans), the open bugs (B4, B5, B9), `imageio-ffmpeg` 0.8.2 in its own PR.
**Open questions:**
- Phase 3: whether there is one, its goal and its planned end (`next_milestone`).
- Still open from before: does South of Midnight need to be the front window? Turn off the NVIDIA overlay before demo recordings?

---

## 2026-11-30 — S1.7.6, F3.3, F3.4 and F2.3 done: every Phase 2 story built

**Worked on:** S1.7.6 (AC2), F3.3 (S3.3.1), F3.4 (S3.4.1-S3.4.3), F2.3 (S2.3.1, S2.3.2); bugs B7, B8, B10, B11 (fixed), B12 (logged)
**Time spent:** 2.25h (estimated: about 09:45 to 12:00)
**Changed:**
- S1.7.6 (PR #47, merged): the AC2 replay ($0.046) passed weakly. The guidance does no harm at circles above the counter, but changed little in front of it (step 30 still pushes into the counter). The owner: pass, but it may need rewording if bumping shows up in later runs. Recorded in `docs/manual-tests.md`.
- F3.3 (PR #48, merged): `report.html` opens on a results table: a row per game, linking to its section, with the reason instead of numbers for a game that was skipped or didn't launch; the run's duration and total cost below. The result line gets `end_time`; older runs use `tester.log`'s times (decision, the owner's choice). B10 fixed: the summary's spend was the largest game's, not the sum ($0.199 instead of $0.784 for the F1.6 run). The owner checked the rebuilt F1.6 report: pass.
- F3.4 (PR #49, merged):
  - S3.4.1: a recovered hang is a Warning (decision logged).
  - S3.4.2: stutter frame counts in the issue list.
  - S3.4.3: FPS table seconds and chart clicks jump the video.
  - B8 ("no game issues"), B7 (the tests' `logman` listing retried; output finally kept) and B11 (duplicate chart ids in multi-game reports) fixed.
  - The owner's browser check, with the accessibility recheck, passed (`docs/manual-tests.md`, `docs/accessibility.md`).
- F2.3 (PR #50, squash-merged on the owner's say-so): `game_smoke_tester/picture_watch.py`, a thread checking the captured picture twice a second during play.
  - Freeze: under 1% change for 10 s while the agent sends input, off menus and loading screens. Black screen: 98% near-black for 10 s.
  - Decision: a watchdog thread, not the agent's steps (screenshots come only every 4-5 s).
  - The agent shares its state through `agent.PlayState`. The stand-in game has `--animate`, `--freeze-*` and `--black-*`. The acceptance test passes.
- B12 logged: PresentMon sometimes catches few or no frames from the stand-in during a full suite run (twice today; the tests pass alone).
- `portfolio.json`: 39 of 39 stories, 4 open bugs (B4, B5, B9, B12).

**Stopped at:** `main` at 3f027b9 with F2.3 merged; every Phase 2 story is Done. The last full suite on F2.3's branch: 386 passed, 3 failed (PresentMon tests, B12; they passed alone). Merged branches not deleted: deleting branches was blocked by the permission check (S1.7.6, S3.3.1, F3.4, F2.3, locally and on GitHub). This entry is on `docs/session-log-2026-11-30`.
**Next step:** Look into B12 (`/fix-bug B12`): run `uv run pytest tests/test_frame_rate.py tests/test_run.py` a few times and see whether PresentMon misses frames after a test that ended a trace session (B7's `logman` WMI error points that way). Then the Phase 2 exit run: 3 to 5 games, about $0.80 and 25 minutes hands off, with NFR3 rechecked (the picture watch adds a thread).
**Open questions:**
- Delete the merged branches (S1.7.6, S3.3.1, F3.4, F2.3), or allow it so the agent can?
- Hints for Silksong, Hi-Fi RUSH, Vampire Survivors and Indiana Jones; the owner's `games.toml` still has no `play_hint` for South of Midnight.
- `portfolio.json` risk "The agent doesn't reach objectives": lower, close or keep? Needs `/report`, which should also note Phase 2's stories are all built.
- Still open from before: does South of Midnight need to be the front window? Turn off the NVIDIA overlay before demo recordings? The monthly budget for `docs/budget.md`.

---

## 2026-11-26 — F1.6 and F1.7 done; S1.7.6 started

**Worked on:** F1.6 (Done-when run), F1.7 (design, S1.7.1, S1.7.3, S1.7.4, S1.7.5), S1.7.6
**Time spent:** 2.5h (estimated: about 10:10 to 12:40)
**Changed:**
- F1.6 (PR #44, merged): the five-game run passed on games 2-5 (the owner touched the PC at the start of game 1): $0.784, 22 min 49 s, all five played, B9 not seen. Recorded in `docs/manual-tests.md`.
- F1.7 design (PR #45, merged): hint, kept target, stuck rule. The 10% threshold was measured on saved runs (`spikes/F1.7-frame-change/`, $0). S1.7.3 and S1.7.4 criteria changed (owner); decision logged.
- F1.7 (PR #46, merged):
  - S1.7.1: `play_hint` in `games.toml`, sent while playing.
  - S1.7.3: `target` and `target_status`, kept until reached or abandoned. AC6, added after the first S1.7.5 run: a new target is ignored while one is kept.
  - S1.7.4: stuck notice after 3 moves that each changed under 10% of the screen (`capture.changed_share`).
  - S1.7.5: first run failed (one marker, then switching between circles; $0.191). The owner's rules went into South of Midnight's hint (pick the circle seen first, then nearest, then leftmost; get really close). Second run passed: two markers used ($0.176).
  - Decisions logged; F1.2, F1.4 and F1.7 design Changes lines; `docs/architecture.md` interface.
- S1.7.6 (owner's suggestion: Hazel walked into the kitchen counter): story added to F1.7, built before F3.3. Decision: option A. AC1 done: the play instructions say to walk around what blocks the way. `spikes/S1.7.6-replay/replay.py` written for AC2, not run.
- Remote branches for F1.6 and F1.7 deleted (owner asked).
- `portfolio.json`: 32 of 39 stories, 5 open bugs.

**Stopped at:** On `feature/S1.7.6-walk-around-obstacles` at 07a2d54 (AC1 committed; not pushed, no PR). S1.7.6 is In progress: AC2 (the paid replay) not run. The full suite was last run on 85e9b31 (331 passed); S1.7.6's vision tests pass (60), but the full suite hasn't run on this branch. `main` at eced70d.
**Next step:** With the owner's go-ahead, run `$env:PYTHONPATH = "."; uv run --env-file .env python spikes/S1.7.6-replay/replay.py` (12 calls, about $0.05, no game needed). The owner judges `runs/s176/replay.md`: with the guidance, does it go around the counter (second run's steps 29-31) while staying at circles above the counter (first run's 20 and 24)? Record AC2 in `docs/manual-tests.md` (F1.7), run the full suite, mark S1.7.6 Done, then push and open the PR. Then `/story F3.3`.
**Open questions:**
- Go-ahead for the S1.7.6 replay (about $0.05).
- `portfolio.json` risk "The agent doesn't reach objectives": lower, close, or keep until the other games have hints? (Needs `/report`.)
- Hints for Silksong, Hi-Fi RUSH, Vampire Survivors and Indiana Jones. The owner's own `games.toml` has no `play_hint` yet: copy South of Midnight's from `games.example.toml`.
- Does South of Midnight need to be the front window to take input? (The owner clicked it at the start of the F1.6 run.)
- Still open from before: turn off the NVIDIA overlay notice before demo recordings? The monthly budget for `docs/budget.md`.

---

## 2026-11-25 — S1.6.4 and S1.7.2 done; F1.6 built, its real run still to do

**Worked on:** S1.6.4, S1.7.2, F1.6 (S1.6.1-S1.6.3), B9
**Time spent:** 1.8h (estimated: 16:48 to 18:38)
**Changed:**
- S1.6.4 (PR #42): the five Phase 2 games in `games.example.toml` (copied to `games.toml`) with their `app_id` and `process`; the example-config test now checks all five. The launcher started and closed each in 8-12 s with nothing left running and a clean captured frame (`spikes/S1.6.4-games/launch_each.py`, no model calls). Indiana Jones first opened on the second monitor; the owner moved it once. Every game shows the NVIDIA app's "Press Alt+Z" notice at start, drawn into its picture.
- S1.7.2 (PR #43, run before F1.7's design as research): replaying saved South of Midnight frames ($0.042), the hint stopped the model pressing buttons at a circle with no prompt (3 of 4 frames without it, 0 with it) and it still pressed Y at a real prompt. Owner: pass. Whether approaching brings the prompt up is left to S1.7.3-S1.7.5.
- F1.6 on `feature/F1.6-multi-game-runs` (3 commits, not pushed yet):
  - S1.6.1: every game runs in turn; each result line has that game's own calls and spend (`Budget.start_game`); exit 1 if any game hit a tester error; Ctrl+C ends the run.
  - S1.6.2: before each game, the previous game's leftovers are ended and noted (a `note` run-log line) and every input released.
  - S1.6.3: once the run's cost cap is reached, the remaining games are skipped without launching ("skipped: cost cap", with their own folder).
  - B9 logged: during long test runs all four XInput slots filled with the Xbox app's synthetic gamepads, so the pad couldn't be read back; the AC2 test checks the pad's own report instead.
- `portfolio.json`: 28 of 38 stories, 5 open bugs (B4, B5, B7, B8, B9).

**Stopped at:** On `feature/F1.6-multi-game-runs`: S1.6.1-S1.6.3 committed (1c78295, a0d7584, c2c9c3c) and this entry uncommitted; nothing pushed, no PR. Full suite on the branch: 281 passed (about 11 minutes now). `main` at 7d49d56. F1.6 isn't done until its manual check.
**Next step:** F1.6's Done-when check: one real run of all five games with `uv run --env-file .env python -m game_smoke_tester games.toml` (about $1, 25-30 minutes, hands off). Check each game has its own result, a problem in one doesn't stop the others, and games 2-5 respond to the controller (B9). Record it in `docs/manual-tests.md` (F1.6), then push the branch and open F1.6's PR. Then `/design F1.7`.
**Open questions:**
- Hints for Silksong, Hi-Fi RUSH, Vampire Survivors and Indiana Jones (for S1.7.1).
- Whether to turn off the NVIDIA app's overlay notice that appears in every game's first frames.
- B9: does it affect real multi-game runs?

---

## 2026-11-25 — S1.4.7 brainstormed; Phase 2 broken down

**Worked on:** S1.4.7 (brainstorm), Phase 2 breakdown (S1.6.4, F1.7, F3.4)
**Time spent:** 0.9h (estimated: 15:52 to 16:47)
**Changed:**
- Brainstorm (PR #39): the vision now says the agent heads for objectives using an optional per-game hint (what objectives look like, never where) and notices when it's stuck; game screenshots and video stay off the repo. Decision "Reaching objectives: per-game hints and a 'stuck' rule": A (per-game text hints) and C (stuck rule, target kept across steps), with an offline replay of saved screenshots as the first check; example screenshots (B) and more thinking (D) set aside. Riskiest assumption: the agent fails at steering (getting close and facing the marker), not at recognising objectives.
- Breakdown (PR #40): Phase 2's plan under the Phases table: planned end 2026-12-02; games South of Midnight, Hollow Knight: Silksong, Hi-Fi RUSH, Vampire Survivors, and Indiana Jones and the Great Circle (GPU stress test); Towerborne left out (online services vs the offline-only constraint); order S1.6.4, S1.7.2, F1.6, F1.7 (design first), F3.3 and F3.4 (with B8), F2.3. New S1.6.4 (configure the games), F1.7 (S1.7.1-S1.7.5, replacing S1.4.7, now Dropped; needs `/design F1.7`), F3.4 (S3.4.1-S3.4.3). `portfolio.json`: 23 of 38 stories; next milestone Phase 2 done on 2026-12-02.

**Stopped at:** On `docs/session-log-2026-11-25-s5` (this entry, uncommitted). `main` at eb872f9 has everything above merged; no other branches. Full suite: 271 passed. Phase 2 is planned and nothing in it is started.
**Next step:** S1.6.4. The owner first launches Hollow Knight: Silksong, Hi-Fi RUSH, Vampire Survivors and Indiana Jones and the Great Circle once each by hand (first-run prompts done; a save to continue from where it helps). Then start a session from `D:\Projects\Games\game-smoke-tester` with `/story S1.6.4`: find each game's `app_id` (`Get-StartApps`) and `process`, add them to `games.toml` and `games.example.toml`, and check the launcher starts and closes each (no model calls). Then S1.7.2, the offline replay check (word South of Midnight's hint first; about $0.05).
**Open questions:**
- South of Midnight's hint wording (for S1.7.1 and S1.7.2), and hints for the other four games.
- Whether Vampire Survivors and Silksong reach gameplay without text entry or online prompts (found during S1.6.4).

---

## 2026-11-25 — Phase 1 closed: retrospective and report

**Worked on:** Phase 1 exit (exit run, end-of-phase checks), B8 logged, /report
**Time spent:** Phase 1 in total: 14h logged (2026-11-23 to 25), plus about 1h closing it; no estimate to compare with.
**Changed:**
- Phase 1 exit run passed (`runs/20261125-144708/`, $0.192); NFR1-NFR5 met (NFR3: the tester costs 4.3% FPS); the threat model filled in; budget recorded ($15 a month, threshold $15; $1.25 spent); an outdated-dependency check added to the commands and the end-of-phase checks; B8 logged.
- Phases table: Phase 1 Done 2026-11-25; Phase 2 Active from 2026-11-25. `portfolio.json`: lifecycle active, health green, Phase 2, the three risks below.

**Retrospective (owner):**
- **Went well:** the agent ran the game and walked the character around within a short time of starting the project.
- **Didn't go well:** the character doesn't consistently interact with the objectives.
- **Change for Phase 2:** fix the bugs, and have the character find and interact with objectives.

**Risks reported:** video lags under heavy GPU load (B5, medium; flagged, CPU encoding later); the agent doesn't reach objectives, weakening the demo (S1.4.7, medium; brainstorm in Phase 2); spend rises with 3-5 games a run (low; caps and budget). No blockers or call-outs.

**Stopped at:** On `docs/phase1-close` (this entry, the Phases table, `portfolio.json`, the NFR5 recheck, the outdated-dependency check and the budget threshold, uncommitted).
**Next step:** Start Phase 2 with `/brainstorm` on S1.4.7 (how the agent finds and interacts with objectives), then `/breakdown` for Phase 2 with the open bugs (B4, B5, B7, B8) in its plan, per the retrospective.
**Open questions:**
- Phase 2's planned end date (for `next_milestone`).
- A recovered hang still makes the verdict Fail. Keep, or make it a Warning?

---

## 2026-11-25 — B5 partly fixed: lighter video encoding, lag reported

**Worked on:** B5
**Time spent:** 0.6h (estimated: 14:08 to 14:44)
**Changed:**
- B5 cause measured (`spikes/B5-video-lag/run_fake.py --real`, $0.194): ffmpeg, not our code. Grabbing and converting a frame stayed at about 6 ms, but writing it to ffmpeg took 36-89 ms in stretches of gameplay; `nvidia-smi` showed NVENC at 1-3% while the game held the GPU's cores at 97-100%, so ffmpeg's GPU route waits for the busy GPU.
- B5 fix (PR #35, owner's choices): videos at most 720p, NVENC preset p1 at 4 Mbit/s; each stretch more than 1 s behind is written as a `video_lag` issue and listed in the report. Regression tests use `tests/slow_encoder.py` (a stand-in ffmpeg taking 10 frames a second). New decision "Lighter video encoding, and video lag recorded" (supersedes the old video decision's size and settings). Check run ($0.172): one lag stretch of 20.1 s, up to 7.8 s behind, flagged (before: about 75 s, up to 16.5 s); video 110 MB instead of 230.
- B5 stays Open, partly fixed. The rest (CPU encoding, then per-frame timestamps) is deferred to after Phase 1 (owner); for Phase 1's exit a lag stretch the report flags is acceptable (B5's entry).

**Stopped at:** On `docs/b5-deferred` (this entry and B5's deferral note, about to be committed with the owner's yes). `main` at 72ef8e1 has the B5 fix merged; no other branches. Full suite: 271 passed. Every Phase 1 story is Done; `portfolio.json` unchanged (23 of 30 stories, 3 open bugs).
**Next step:** Close Phase 1. Start a session from `D:\Projects\Games\game-smoke-tester` and run the exit run on South of Midnight (`uv run --env-file .env python -m game_smoke_tester games.toml`, about $0.17), then check each Phase 1 exit criterion against its report and video. Then the end-of-phase checklist (`testing.md`): full suite, coverage review, every NFR verified and dated (NFR3 needs an A/B FPS check with and without the tester; NFR1 needs `docs/budget.md`), security and accessibility end-of-phase passes, spend and hours, then `/report` for the Phases table and `portfolio.json`.
**Open questions:**
- Monthly budget and a Google AI Studio spend alert (NFR1); `docs/budget.md` is still blank. Today's real runs cost about $0.12-0.19 each.
- S1.4.7: when to `/brainstorm` how to make the agent reach objectives.
- A recovered hang still makes the verdict Fail. Keep, or make it a Warning?
- The report lists a stutter by its time only; show its count? Make the FPS chart clickable?
- The Phase 2 demo needs `cost_cap_usd` above the $2 default.

---

## 2026-11-25 — B6 fixed, B5 confirmed, S1.5.3 and S1.4.6 built; Phase 1 stories done

**Worked on:** B5, B6, S1.5.3, S1.4.6 (S1.4.7 added), B7
**Time spent:** 1.9h (estimated: the last entry at 12:12 to the last merge at 14:03)
**Changed:**
- B5 (PR #31, parked): `spikes/B5-video-lag/` measures the video writer. Four free setups on South of Midnight's title screen (recording alone, with the screenshot helper, the full run with the fake model, and with the Game Bar widget pinned) never lagged: 5-10 ms of each 33 ms frame. Then S1.4.6's real run came out 7.9 s short (219.9 s for 227.8 s) with no extra tools, so B5 reproduces in real gameplay and now looks like a Phase 1 blocker (evidence in B5's entry).
- B6 (PR #30, fixed, found while measuring B5): `IsHungAppWindow` called South of Midnight hung at its title screen while it rendered about 230 FPS and answered every message, so runs could end with a false "stopped: hang". The watchdog now pings the window (`WM_NULL`, 0.5 s timeout, twice a second; unanswered for 5 s is a hang). New decision supersedes the hang-detection part of the old one. The fake-model run then played its full 3 minutes.
- S1.5.3 (PR #32): every launch gets a kill-on-close job kept open for the session (a Game Pass game added once found); PresentMon gets its own (owner's yes). Killing the tester outright mid-session on South of Midnight left no game, PresentMon or ffmpeg. AC2 accepted from the scripted kill (owner). Found: a process already in another job only joins a job that can nest inside it.
- S1.4.6 (PR #33): the "play" prompt heads for objective markers, waypoints and button prompts and presses the prompted button; the model's notes (last 10) go with every prompt and into step lines; thinking stays low (owner). AC3's real run ($0.177) pressed prompts (Y Inspect, B Back) and kept useful notes but didn't reach all the markers; the owner didn't judge it purposeful. AC3 narrowed to what passed (owner's yes); new S1.4.7 "Reach the game's objectives" (Backlog, Phase 2) holds the rest, to brainstorm.
- B7 logged (Open): a PresentMon test failed once in a full suite run; passed 7 times since.
- `portfolio.json`: 23 of 30 stories done, 3 open bugs (B4, B5, B7).

**Stopped at:** On `docs/session-log-2026-11-25-s3` (this entry and `portfolio.json`'s counts, uncommitted). `main` at 10a8106 has everything above merged; no other branches. Full suite: 268 passed, nothing left running. Every Phase 1 story is Done; Phase 1 needs B5 fixed, then its exit run and end-of-phase checks.
**Next step:** Start a session from `D:\Projects\Games\game-smoke-tester` with `/fix-bug B5`: do one real run (about $0.15) with the video writer's lag and timings measured (adapt `spikes/B5-video-lag/run_fake.py` to use the real model, or add the same timings to a real run), to see whether ffmpeg's writes block or the conversion is too slow in gameplay, then fix. Then the Phase 1 exit run.
**Open questions:**
- S1.4.7: when to `/brainstorm` how to make the agent reach objectives (ideas in its notes).
- A recovered hang still makes the verdict Fail (F3.2's rules). Keep, or make it a Warning?
- The report lists a stutter by its time only; show its count too? Make the FPS chart clickable?
- Video size: 230 MB for 255 s at 8 Mbit/s. Lower it (about 4 Mbit/s)? May help B5.
- Monthly budget and a Google AI Studio spend alert (NFR1); `docs/budget.md` is still blank. Today's real runs: $0.122, $0.177, plus earlier runs.
- The Phase 2 demo needs `cost_cap_usd` above the $2 default.

---

## 2026-11-25 — F2.2 built and checked; F2.1 designed and built; B5 found

**Worked on:** F2.2 (S2.2.1, S2.2.2), F2.1 (design, S2.1.1, S2.1.2), B5
**Time spent:** 2h (estimated: the restart at 10:10 to the last merge at 12:10)
**Changed:**
- F2.2 (PR #25): `frame_rate.py` runs PresentMon on the game's process and turns its frame times into FPS per second, and for the play period average, 1% low, stutters and frame drops, in the run-log formats F3.2 fixed. Risk checks first (`spikes/F2.2-presentmon/`): PresentMon traces unelevated, stops cleanly on Ctrl+Break, and shares `time.monotonic()`'s clock; pygame's default window is invisible to it, so the stand-in got `--direct3d`. A test found that a killed PresentMon leaves a cut-off last CSV row; now skipped.
- F2.2 manual check (PR #26): passed. Game Bar's FPS tab shows only a 60 s average, so `spikes/F2.2-presentmon/overlay_shots.py` took timed screenshots of the widget; its four 60 s averages during play were within 2% of the report's (10% allowed). Clicking the stutter jumped the video to a visible hitch (owner). The F2.2 steps in `docs/manual-tests.md` now use that method.
- B5 logged (PR #26, Open): with the GPU at 97-100% (game uncapped, widget and screenshots running), the video was 198.1 s for a 229.8 s session and the tester took 37 s to stop it; while behind, video time drifts from the run log.
- The "Service for Intel(R) PresentMon API clients" in Task Manager is Intel's graphics software's own service, started at boot; not the tester's.
- F2.1 design (PR #27, approved): a `Watchdog` thread; any exit before the session ends is a crash; hangs by `IsHungAppWindow`, given 30 s to recover. Two decisions logged. S2.1.1 AC1 now ends "and the session stops"; new S2.1.2 AC3 for a hang that doesn't recover (owner's yes).
- F2.1 build (PR #28): `watchdog.py`; `run.py` runs it beside the recorder and frame times; `run_log.py` locks each write; the stand-in got `--hang-after` / `--hang-for`. Risk checks (`spikes/F2.1-watchdog/`): a stalled pygame window reads hung about 4.6 s in; South of Midnight's process opens fine. Acceptance test (a crash run and a hang run through the run command) passes.
- `portfolio.json`: 21 of 29 stories done, 2 open bugs.

**Stopped at:** On `docs/session-log-2026-11-25-f2` (this entry and `portfolio.json`'s counts, uncommitted). `main` at 62cdfc2 has F2.2, its manual check, the F2.1 design and F2.1 merged; no other branches. Full suite: 252 passed, nothing left running; it now takes about 6.5 minutes (the hang tests use real stalls). Phase 1 still needs S1.4.6 and S1.5.3; B4 and B5 are open.
**Next step:** Start a session from `D:\Projects\Games\game-smoke-tester` with `/fix-bug B5`: first measure how far the recorder's writer falls behind (frames due minus written, logged every few seconds) during a South of Midnight run with the Game Bar widget pinned, to confirm ffmpeg is the bottleneck, then fix. Or `/story S1.5.3` (close the game when the tester is killed).
**Open questions:**
- A recovered hang still makes the verdict Fail (F3.2's rules). Keep, or make it a Warning?
- The report lists a stutter by its time only; show its count too?
- Make the FPS chart clickable (jump the video to a second)?
- Video size: 230 MB for 255 s at 8 Mbit/s. Lower it (about 4 Mbit/s)? May also help B5.
- Monthly budget and a Google AI Studio spend alert (NFR1); `docs/budget.md` is still blank.
- The Phase 2 demo needs `cost_cap_usd` above the $2 default.
- When to build S1.4.6 (play with purpose).

---

## 2026-11-25 — B3 fixed, B4 diagnostics, F2.2 designed

**Worked on:** B3, B4, F2.2 (design)
**Time spent:** 0.9h (estimated from the session's timestamps)
**Changed:**
- B3 (PR #21): the leftover stand-in game came from the test fixtures' cleanup. A bare kill loop stopped at the first tagged process that had already exited (`NoSuchProcess`) and left the rest running; that run ended "209 passed, 1 error". New `tests/tagged.py` `end_tagged()` (skips gone processes, waits, lists again) is used by both `tag` fixtures; regression test `tests/test_tagged.py`. Not reproduced live: the test makes the race certain.
- B4 split from B3 (owner): the "no window within 30 s" error is a different test and run. No crash event or captured stderr was found. PR #22: a launch timeout now says which of its processes were running (or none) and their visible windows; 3 tests. B4 stays open until it happens again.
- F2.2 design (PR #23, approved): PresentMon console 2.6.0.0 from winget, the owner in Performance Log Users, `MsBetweenPresents` with QPC timestamps on the run log's clock. FPS charted for the whole session; average, 1% low (99th-percentile frame time), stutters (over 50 ms, one issue per second) and frame drops (fixed 30 floor) for the play period only. Two decisions logged; `architecture.md` updated. S2.2.1 AC2 now says "FPS not recorded", and S2.2.2 AC3 lists stutters per second (owner's yes).

**Stopped at:** On `docs/session-log-2026-11-25` (this entry and `portfolio.json`'s `as_of`, uncommitted). `main` at 2f5d9a9 has B3, B4's diagnostics and the F2.2 design merged; no other branches. Full suite: 213 passed, no stand-in game left running. The owner is installing PresentMon, joining Performance Log Users and restarting. Phase 1 still needs F2.1, F2.2, S1.4.6 and S1.5.3; F2.1 has no design yet.
**Next step:** After the restart, check `whoami /groups` lists `BUILTIN\Performance Log Users` and `presentmon --help` runs, then start a session from `D:\Projects\Games\game-smoke-tester` with `/story F2.2`. Check the design's three risks first: PresentMon can trace unelevated, Ctrl+Break stops it cleanly, and it sees the pygame stand-in's frames (if not, add the stand-in's Direct3D option).
**Open questions:**
- B4: watch for the next "no window within 30 s"; the message now says why.
- Video size: 230 MB for 255 s at 8 Mbit/s. Lower it (constant quality, about 4 Mbit/s)?
- Monthly budget and a Google AI Studio spend alert (NFR1); `docs/budget.md` is still blank.
- The Phase 2 demo needs `cost_cap_usd` above the $2 default.
- When to build S1.4.6 (play with purpose) and S1.5.3 (tester killed).

## 2026-11-24 — F3.1 video and F3.2 report built; B2 fixed; B3 found

**Worked on:** F3.1 (S3.1.1), F3.2 (S3.2.1-S3.2.3), B2, B3
**Time spent:** 2h (estimated from timestamps, after the previous entry)
**Changed:**
- F3.1 session recording (PRs #15 design, #16): `recorder.py` pipes the window capture (now 30 fps) to ffmpeg from `imageio-ffmpeg` (bundles ffmpeg 9.0.2; `h264_nvenc` works on the RTX 4060), H.264 fragmented MP4 up to 1080p, video time = wall time and the run log's zero. `run.py` records every game.
- F3.2 run report (PRs #17 design, #19): `report.py` writes one self-contained `report.html` per run (verdict, facts, video beside the agent's steps with highlighting and click-to-jump, issue list, FPS chart and table, "not recorded" with reasons; everything escaped; offline). Built at the end of every run; `python -m game_smoke_tester.report <run folder>` rebuilds it. Run-log formats for F2.1/F2.2 fixed in `docs/design/F3.2.md`. `docs/accessibility.md` created; NFR5 met (owner's keyboard, zoom and Narrator pass; contrast calculated).
- B2 (PR #18): the capture crop took in a row of window border at 150% scaling depending on window position; trimmed 2 px off every edge.
- Manual checks: real South of Midnight run with video and report checked against the video by the owner ($0.128); sample and 500-step reports checked.
- B3 logged (open): see Stopped at.

**Stopped at:** On `docs/session-log-2026-11-24-f3` (this entry, B3 and the portfolio's open bug count, uncommitted). `main` at 83fbdd6 has F3.1, B2 and F3.2 merged. Full suite: 208 passed, 1 error (B3) in the last run; 209 passed in the three runs before. **A leftover stand-in game (PIDs 16972 and 44472, `--tag eaaeb170...`, started 16:56) may still be running**: the agent wasn't allowed to end it; the owner can run `taskkill /PID 16972 /T /F`. Phase 1 still needs F2.1, F2.2, S1.4.6 and S1.5.3.
**Next step:** Start a session from `D:\Projects\Games\game-smoke-tester` with `/fix-bug B3`: find which test starts a tagged stand-in game without ending it (the tags come from `test_launcher.py` and `test_run.py`), and why a stand-in window can take over 30 s. Then `/design F2.2` (frame times: PresentMon or similar; must write the `fps` lines and summary fixed in the F3.2 design; also measures NFR3).
**Open questions:**
- Video size: 230 MB for 255 s at 8 Mbit/s. Lower it (constant quality, about 4 Mbit/s) as a small change to the F3.1 encoder options?
- Monthly budget and a Google AI Studio spend alert (NFR1); `docs/budget.md` is still blank.
- The Phase 2 demo needs `cost_cap_usd` above the $2 default.
- When to build S1.4.6 (play with purpose) and S1.5.3 (tester killed).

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
