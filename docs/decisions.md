# Decisions

Design and technology decisions for this project, newest first. When to log
one, and the entry format: the standard's `decisions.md`. Never rewrite an
accepted entry: add a new one and mark the old one `Superseded by`.

---

## 2026-11-24 - Controller spike result: keep ViGEmBus and vgamepad

**Status:** Accepted

**Context:** S1.1.1 tested the 2026-11-23 decision on this PC against
South of Midnight (results in `docs/manual-tests.md`).

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Keep ViGEmBus 1.22.0 + `vgamepad` 0.2.0 | Proven here: A, B, left stick and D-pad all reached the game, with or without window focus; the pad unplugs cleanly, including on Ctrl+C | Same trade-offs as 2026-11-23 | $0 |
| Switch to VIIPER | Maintained, no custom kernel driver | Nothing wrong with the current choice to fix; more setup | $0 |

**Decision:** Keep ViGEmBus 1.22.0 with `vgamepad` 0.2.0. The approach
works; go on to `/stack`.

**Why:** Input reaches a Game Pass game, which is what the spike had to
show.

**Trade-offs accepted:** Only one game tested (the owner narrowed S1.1.1
AC2 to one game; a second can be tried later). Lessons the product must
handle:
- The first virtual pad on a PC can fail with
  `VIGEM_ERROR_TARGET_NOT_PLUGGED_IN` while Windows sets up its Xbox 360
  driver: retry the plug-in.
- `pad.get_index()` is ViGEm's bus serial, not the XInput slot: use
  `vigem_target_x360_get_user_index`.
- Unplugging can take over 0.5 s: poll before checking it's gone.
- Unplugging while the game runs makes it show "reconnect game
  controller": keep the pad plugged in until the game has closed.

**Revisit if:** the second game doesn't respond, or as in the 2026-11-23
entry.

---

## 2026-11-23 - Virtual Xbox controller: ViGEmBus, driven from Python with vgamepad

**Status:** Accepted

**Context:** The agent presses buttons on a virtual Xbox controller, and the
controller spike (S1.1.1) has to prove that input reaches PC Game Pass
games before anything is built on it. A virtual controller needs a driver,
which is a new dependency. ViGEmBus, the usual choice, was retired in
November 2023: its repo is archived, and its successor (VirtualPad) has no
public release and is reportedly proprietary. Microsoft's `InputInjector`
gamepad API needs a restricted UWP capability, and nothing shows it reaching
XInput games from a desktop app.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| ViGEmBus 1.22.0 (final release) with the Python `vgamepad` package (MIT) | Simplest and best proven: signed kernel driver, used by x360ce and DS4Windows; games see a real Xbox 360 pad | Retired, so no future fixes; kernel driver; `vgamepad` bundles an older ViGEmBus installer and ViGEmClient.dll | $0 |
| VIIPER with usbip-win2 | Open source and maintained; emulates in user space over USBIP, with no custom kernel driver | v0.x, Xbox 360 pad only, two installs, less proven with games | $0 |
| Try both in the spike | Settles the long-term choice now | More spike work before the first result | $0 |

**Decision:** ViGEmBus 1.22.0, installed by the owner from the official
release, scripted with `vgamepad` 0.2.0 installed with
`VGAMEPAD_SKIP_VIGEMBUS_INSTALL=true`.

**Why:** It's the simplest option and the most proven, which is what a
spike that tests whether the idea works at all needs.

**Trade-offs accepted:** A retired driver with no future fixes. A kernel
driver on the owner's PC. `vgamepad` ships only as a source package whose
`setup.py` launches its bundled ViGEmBus 1.17 installer on any build,
including `pip download`. Its detection doesn't recognise the 1.22
install's name ("ViGEm Bus Driver"), so the skip variable is required.

**Incident, same day:** while inspecting the package, the agent ran
`pip download vgamepad`, which started the bundled 1.17 installer without
the owner's go-ahead. The agent stopped it partway, which left the driver
installed but not registered. The owner repaired it by installing 1.22.0
from the official release (driver 1.21.442.0, listed in Apps & Features).
Rule from now on: the agent never installs, downloads-and-builds or runs a
package that launches an installer without telling the owner first, and
inspects packages by reading their files, never by building them.

**Revisit if:** the spike shows input doesn't reach Game Pass games, a
Windows update breaks the driver, or VIIPER reaches a stable release with
Xbox One/Series support.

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
