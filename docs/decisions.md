# Decisions

Design and technology decisions for this project, newest first. When to log
one, and the entry format: the standard's `decisions.md`. Never rewrite an
accepted entry: add a new one and mark the old one `Superseded by`.

---

## 2026-11-23 - Start fresh instead of extending game-ai-harness

**Status:** Accepted

**Context:** `game-ai-harness` (D:\Projects\Games\game-ai-harness) set out
to build an AI harness that plays and tests games, ending with games whose
code you don't own. In practice it went deep on white-box QA of one small
browser game (Snack Attack): reading `window.gameAPI` state, frame
stepping, deterministic seeds, 29 invariants, golden runs, mutation testing
and a fuzzing player. Black-box play, its next roadmap item, was never
started. The new goal is a proof of concept to demo in interviews, focused
on "does this game run well on my PC?" for the owner's Xbox / PC Game Pass
library. Those games have no state API, can't be frame-stepped and don't
replay deterministically.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Extend `game-ai-harness` with a black-box adapter | Reuses the dashboard, recorder and replay viewer | Its architecture assumes a state API, determinism and frame stepping; most of the code (invariants, goldens, mutation) doesn't apply to commercial games; the demo story gets muddied by unrelated parts | $0 |
| Start a new project, black-box first, PC Game Pass installed locally | Built around what commercial games allow (pixels in, controller out); small scope fit for a demo; a clear story | Rebuilds recording and report pieces; the old work isn't shown directly | API usage per run |
| Start new, target Remote Play or Cloud Gaming | Covers console-only titles | Measures the video stream, not this PC, so it doesn't answer "does it run well on my setup"; extra latency | API usage per run |

**Decision:** Start a new project, `game-smoke-tester`, black-box from day
one, testing PC Game Pass games installed on this PC. The old repo stays as
a reference; ideas carry over (adapter pattern, recording format of meta /
step / result lines, live dashboard and replay viewer, rules reshaped as
generic watchdogs), code does not.

**Why:** Commercial games only offer the screen and a controller, so the
design should start there instead of retrofitting it. Running locally is
the only option that measures this PC's performance. A narrow scope (launch,
reach gameplay, play briefly, watch for crashes, freezes and frame drops,
report with video) is what makes a reliable interview demo.

**Trade-offs accepted:** No ground-truth game state, so checks are generic
(crash, hang, black screen, FPS) rather than game rules. Runs aren't
reproducible. A vision model decides seconds apart, so the agent gets
through menus and moves around but won't play fast games well. Online and
multiplayer games are out (anti-cheat risk to the account).

**Revisit if:** virtual controller input doesn't reach Game Pass games (the
first spike checks this), or the goal moves from "does it run" to QA of
games the owner builds.
