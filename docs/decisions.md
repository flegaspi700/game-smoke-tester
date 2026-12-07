# Decisions

Design and technology decisions for this project, newest first. When to log
one, and the entry format: the standard's `decisions.md`. Never rewrite an
accepted entry: add a new one and mark the old one `Superseded by`.

---

## 2026-12-07 - B5 won't fix: keep NVENC, keep reporting the lag

**Status:** Accepted

**Context:** B5: the video falls behind while a game holds the GPU at
97-100%, because ffmpeg's NVENC route waits for the busy GPU. The lighter
encoding of 2026-11-25 (720p, preset p1) reduced it, and each stretch more
than 1 s behind is a `video_lag` issue in the run log and the report. Since
then it has shown up on South of Midnight only: 2 of its last 4 real runs
(`runs/20261130-145601/`, up to 6.7 s behind for 19.7 s;
`runs/20261203-123956/`, up to 5.7 s behind for 26.1 s), and in none of the
other four games' runs.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Won't fix: keep NVENC and the lag record (simplest) | Nothing to build; the report already says where the video runs late | The video can still run several seconds late on a GPU-bound game | $0 |
| CPU encoding (libx264, fastest preset, 720p) | About a one-line change; off the busy GPU | Takes CPU from the game: one real run and the NFR3 check to verify | About $0.20 |
| Per-frame timestamps (PyAV) | Can never drift: choppier under load, but in step | A new dependency, a design, about a day's work | $0 |

**Decision:** Won't fix. B5 is closed as partly fixed: NVENC at 720p stays,
and lag stretches stay recorded and listed in the report.

**Why:** The owner's call, as B5's next step in Phase 3's plan: the lag is
limited to one game and already flagged where it happens, so it isn't worth
an encoder change now.

**Trade-offs accepted:** On South of Midnight (and any game that keeps the
GPU fully busy) the report's step highlighting and click-to-jump can land
several seconds late, and the end of the session can be missing from the
video, inside the stretches the report flags.

**Revisit if:** lag stretches show up in most runs or in other games, or
matter for a demo: CPU encoding first (one real run and the NFR3 check),
then per-frame timestamps. This supersedes the "Revisit if" of 2026-11-25
(lighter video encoding) as B5's resolution.

---

## 2026-12-03 - Control panel: FastAPI and uvicorn, polling, a separate run process

**Status:** Accepted

**Context:** Phase 4, F5.1-F5.3: a page on `127.0.0.1` to list games and
runs, start and stop a run, and watch its steps within 2 s. One user on
this PC. Design: `docs/design/F5.1.md`.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Server: Python's `http.server` (simplest) | No new dependency | Hand-written routing, JSON and static files | $0 |
| Server: FastAPI 0.165 with uvicorn 0.55 | Clear routes and JSON, static files built in; well known | Two new dependencies, pulling in Starlette, Pydantic and a few more | $0 |
| Server: Flask | Small and well known; synchronous like the tester | One new dependency; its own dev server | $0 |
| Live feed: the page polls once a second (simplest) | A refresh catches up by itself (S5.3.1 AC2); nothing to keep open | Up to 1 s late, within the 2 s needed | $0 |
| Live feed: server-sent events | Each line at once | A connection to keep and reconnect; more to test | $0 |
| Run: a separate process running the run command (simplest) | The same code path as the command line, all its cleanup kept; a failed run can't take the panel down | Steps are read back from the run log; stopping needs a signal (a stop file) | $0 |
| Run: a thread in the panel | Direct access to the steps | A bad run can take the panel down; the cleanup paths change | $0 |

**Decision:** FastAPI and uvicorn (plain `uvicorn`, not `uvicorn[standard]`),
bound to `127.0.0.1`. The page polls once a second. Each run is a separate
process of the run command, stopped through a stop file.

**Why:** The owner's call. FastAPI over the built-in server for clearer
routes and a well-known stack to show. Polling and a separate process
because they're the simplest that meet the criteria.

**Trade-offs accepted:** New dependencies. FastAPI 0.165.1 came out today,
so pin 0.165.0 (2026-11-18), with uvicorn 0.55.0 (2026-11-28). All of them
ship Windows wheels for Python 3.14, so nothing is built and no installer
runs (PyPI, checked 2026-12-03). Tests use a real uvicorn and `urllib`,
not `TestClient`, which would add `httpx`.

**Revisit if:** polling misses the 2 s target, or the panel needs to push
to more than one page at a time.

---

## 2026-11-30 - Combined actions and move plans: a "move" kind and "then"

**Status:** Accepted

**Context:** F1.10. The agent does one action per step, a step every 3.5 s
on Gemini 4 Hydrogen (about 9 s on 3.8 Flash), so it can't jump while
moving or steer in the air: Silksong's Hornet can't get onto ledges, and
Hi-Fi RUSH's Chai got stuck on a railing (the owner's notes, 2026-11-30).

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Combined action: one new kind `move` (stick + a button, tapped or held for `button_hold_s`) | One shape covers jump-while-moving and a held jump; one more kind for the model | An optional field for one kind | Small |
| Combined action: two kinds, `stick_press` and `stick_hold` | Each simple | Two more kinds to choose from; no jump held for part of a move | Small |
| Plan: keep `action`, add optional `then` (up to 2 more) | Older run logs, the report and most tests unchanged; fields written only when used | Two places an action can be | Small |
| Plan: `action` becomes `actions`, a list of 1-3 | One shape | Every reply, parser, run log, report and many tests change; old run logs need a fallback | Medium |
| When: while playing only | Menus keep one look per press (the New Game slip, S1.8.2) | Menus stay one step at a time | - |
| When: always | Faster through menus | A wrong plan on a menu does more before the next look | - |

**Decision:** a `move` kind with optional `button_hold_s`; plans as
`action` plus up to 2 `then` actions, at most 10 s together; both only with
the "play" goal. Design: `docs/design/F1.10.md`.

**Why:** The owner's call, following the recommendations: the smallest
change to the reply and the run log, and no risk added on menus.

**Trade-offs accepted:** A plan runs up to 10 s without a new screenshot;
the stop signal and play time are checked between its actions.

**Revisit if:** S1.10.4's replay or run shows the model misusing plans
(long plans for plain walking), or a game needs plans in menus.

---

## 2026-11-30 - Vision model: Gemini 4 Hydrogen

**Status:** Accepted

**Context:** S1.8.1. `gemini-3.8-flash` was slow in the Phase 2 exit runs
(14, 9 and 3 calls timed out at 30 s), and its price doubles on
2027-01-01. 20 saved frames from those runs (the moments that went wrong
and some that went right), each with what the agent had at that step,
were sent to every model the key can use for this
(`spikes/S1.8.1-model-compare/compare.py`, `runs/s181/`; one reply per
frame, and replies vary).

**Options considered:**

| Option | Pros | Cons | Cost (2027 prices, per M tokens) |
|---|---|---|---|
| `gemini-3.8-flash` (current) | Proven in three exit runs; sensible replies | Median 8.3 s a reply, slowest 27.5 s (near the timeout); flip-flopped left/right on Silksong | $1.50 / $7.50; $0.13 a game at 33 calls |
| `gemini-4-hydrogen` | Median 2.8 s, slowest 4.5 s; as good or better: consistent on Silksong (away from the cage and the dead-end wall), best at Hi-Fi RUSH's railing | Picked "New Game" instead of Continue at South of Midnight's menu once; more output tokens a call | $1.50 / $7.50; $0.19 a game at 33 calls |
| `gemini-3.5-flash-lite` | Median 1.1 s; cheapest | Weakest when stuck (Hi-Fi RUSH's railing, Indiana Jones' open passage, Silksong's wall) | $0.30 / $2.50; $0.03 a game |
| `gemini-nano-banana-2.1` | — | An image model: refuses the LOW thinking level, and otherwise answers with an image, not text | $1.50 / $7.50 text, $30 images |
| Gemini 4 Argon, Carbon | Newest | $4 / $20 from 2026-12-01, about 2.7 times the cost | — |

**Decision:** `gemini-4-hydrogen`, through the same `google-genai` SDK
(S1.8.2 switches to it).

**Why:** The owner's call. About 3 times faster than 3.8 Flash with no
timeouts in the comparison, and as good or better on the moments that
went wrong, at the same 2027 price.

**Trade-offs accepted:** Faster replies mean more steps in the same play
time, so more calls a game: about twice as many would make about $0.35-0.40
a game, near the $2 cap for five games (S1.8.2's real run measures it).
Its menu slip ("New Game") needs watching: a prompt line or hint if it
recurs.

**Revisit if:** It picks a harmful menu option in a real run, the cost a
game passes $0.40, or it times out like 3.8 Flash did.

---

## 2026-11-30 - A freeze is a picture changing under 0.1%, not 1%

**Status:** Accepted

**Context:** B13. In the Phase 2 exit run, Silksong got three false
freezes and a Fail verdict: Hornet, small in a still 2D scene, attacking
in place changed 0.1-0.8% of the picture, under S2.3.1's 1%. The game was
running at about 238 FPS.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| 1. A stricter "still": under 0.1% of the pixels changing | One constant; a picture that has really stopped changes 0%; the stand-in's freeze is still caught | A frozen game with a moving overlay (a spinner) could be missed | $0 |
| 2. Still picture and the game's frames dropping or stopping (PresentMon) | Fewer false alarms | Misses a game stuck presenting the same frame; more code | Small |
| 3. Freeze checks off per game (2D games) | Simplest | Hides real freezes in those games | Small |

**Decision:** 1. S2.3.1 AC1 now says under 0.1%.

**Why:** The owner's call, following the recommendation. Replaying the
exit run's five videos through the check: at 1%, Silksong's false freezes
come back; at 0.1%, none in any game.

**Trade-offs accepted:** A freeze with something small still moving on
screen (a loading spinner, falling particles) may not be reported.

**Revisit if:** A real freeze is missed for that reason; then option 2.

---

## 2026-11-30 - Freezes and black screens: a watchdog thread on the captured picture

**Status:** Accepted

**Context:** F2.3 (no design). A freeze is a picture changing over under
1% of its pixels for 10 s while the agent sends input, off menus and
loading screens (S2.3.1); a black screen is 98% or more near-black for
10 s (S2.3.2). The agent takes a screenshot about every 4-5 s (median in
the F1.6 run, up to 29 s apart), so 10 s spans only 2-3 of them.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| A. A watchdog thread, as F2.1's: the latest captured picture twice a second; the agent shares its screen type and last input (`agent.PlayState`) | Start and duration to about 0.5 s; a slow model call can't hide or stretch a problem | A thread and shared state | Small; a 1024-px picture compared twice a second |
| B. In the agent loop, on each step's screenshot | Simplest; the loop already knows the screen type and input | Times only to a step (4-5 s); a slow call stretches or hides one | Smallest |
| C. A design first (`/design F2.3`) | Reviewed before building | Slower for a small feature | Half a day |

**Decision:** A. The checks are a pure `PictureChecker` (unit-tested with
made-up pictures and times) inside a `PictureWatch` thread
(`game_smoke_tester/picture_watch.py`). Problems are written when they end,
or when the session ends, before the result line. Play goes on.

**Why:** The owner's call, following the recommendation: accurate times
for the report and the video, as the hang watchdog gives.

**Trade-offs accepted:** One more thread per session. A black picture
isn't also a freeze. A freeze needs input sent after the picture stopped
changing, so a frozen picture while the agent only waits isn't reported.

**Revisit if:** The checks cost the game measurable FPS (NFR3), or real
games give false freezes (a static scene while pressing a dead button).

---

## 2026-11-30 - A recovered hang is a Warning

**Status:** Accepted

**Context:** S3.4.1. F3.2's verdict rules (2026-11-24, report) made every
hang a Fail. Since F2.1 (2026-11-25, hangs) a game gets 30 s to recover
from a hang, and the watchdog records whether it did (`"recovered"` in
the hang's issue line). A short stall the game came back from then failed
a game that played on fine.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| A. A recovered hang is a Warning ("1 hang (recovered)"); not recovered, or no `recovered` field (older run logs), stays a Fail | The verdict matches what the owner sees in the video; older reports don't change | A long stall that recovered is only a Warning | Small |
| B. Keep every hang a Fail | No change | A game that recovered and played fine still fails | $0 |

**Decision:** A, as S3.4.1's criteria say (the owner's, written at the
Phase 2 breakdown).

**Why:** A stall the game recovers from is worth flagging but isn't a
failure to run; a hang that ends the game still fails it.

**Trade-offs accepted:** How long the hang lasted shows in the issue list,
not the verdict.

**Revisit if:** Recovered hangs turn out to hide real problems in demo
runs.

---

## 2026-11-30 - The run's duration in the report: end_time in the result line, tester.log for older runs

**Status:** Accepted

**Context:** S3.3.1's results table shows the run's duration. The run
logs record each game's start (`start_time` in the meta line) but not
when a game or the run ended, so the report had nothing to work it out
from.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| A. Stamp `end_time` in each game's result line; duration = first start to last end | Plain data in the run log, dated, with its offset | Leaves out the last game's close (up to 15 s); older runs show "not recorded" | Small |
| B. The first and last times in the run's `tester.log` | The whole run, closing included; works for older runs | Depends on a text log's line format; its times have no date | Small |
| C. Both: A, with B as the fallback for runs from before A | Exact for new runs, and older runs (such as the F1.6 five-game run) still get a duration | A little more code | Small |

**Decision:** C.

**Why:** The owner's call. Old runs, including the F1.6 run used for the
demo, keep a duration when their report is rebuilt.

**Trade-offs accepted:** A new run's duration leaves out the last game's
close (up to 15 s). The fallback takes a last time before the first as
the next day, so a run over 24 hours would be wrong (not expected).

**Revisit if:** The run gets a run-level log of its own.

---

## 2026-11-26 - Walking around obstacles: guidance in the play instructions

**Status:** Accepted

**Context:** S1.7.6. In both S1.7.5 runs Hazel walked into the kitchen
counter on the straight line to a circle and took a while to go around
it (`runs/20261126-121719/` 130-147 s; `runs/20261126-114657/` 90-128 s).
The stuck rule didn't fire: the 3D camera kept the screen changing.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| A. A line in the play instructions: walk around something blocking the straight line to the target, on the open side, instead of pushing into it | Smallest; every game gets it; checkable offline on the saved frames | Still the model's judgement, one step at a time | $0 per step; about $0.05 to check |
| B. Short move plans: 2-3 moves in one reply | Going around is one decision instead of several | Reply format and design change | Fewer calls per manoeuvre; half a day |
| C. More thinking while playing | Better spatial judgement | 2-4 times the cost per play step, slower steps | More per run |

**Decision:** A, checked by replaying the saved counter frames with and
without the guidance (S1.7.6 AC2).

**Why:** The owner's call, following the recommendation: the cheapest
change aimed at what was seen, and the replay shows its effect before a
real run.

**Trade-offs accepted:** One step at a time, the model may still take a
few steps to get around. B and C stay set aside.

**Revisit if:** The replay shows no change, or later runs still lose time
at obstacles: B next.

---

## 2026-11-26 - After S1.7.5's first run: the owner's rules in the hint, and a target kept until ended

**Status:** Accepted

**Context:** S1.7.5's first real run failed (`runs/20261126-114657/`,
$0.191). The agent recognised the circles and kept its first target for
77 s until the "Y Inspect" prompt showed, but needed that long to get
close enough. With several circles on screen afterwards it switched
targets about 8 times and reached none. The owner suggested recording
their own play as a "good scenario" to show the model.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| A. The owner's knowledge in the hint, and a target that a new one can't replace until it's reached or abandoned | Aims at both failures seen; small; no cost per step | Still text; the model must judge "really close" from pictures | $0 per step; about $0.20 per check run |
| B. Labelled example screenshots from the owner's play, sent with each play step (the 2026-11-25 decision's B) | Shows what "close enough" looks like | Doesn't stop the switching; images in every call; a design change | About +$0.05-0.15 a game |
| C. A recorded demonstration: the owner's controller inputs with the video | Closest to "do what I did" | A new recording tool and design; days; doesn't fit before Phase 2 ends | Bigger prompts |

**Decision:** A. The owner gave the rules without needing to play:
Hazel must get really close to a marker for its prompt; with several
markers, pick the one seen first, then the nearest, then the one on the
left. They go in South of Midnight's `play_hint`. A target named while one
is kept is ignored (S1.7.3 AC6), and the system instruction says to keep
the target until it's reached or abandoned.

**Why:** The owner's call, following the recommendation: the run showed
recognition wasn't the problem; getting close and committing were.

**Trade-offs accepted:** A model that wrongly keeps an unreachable target
depends on abandoning it (the stuck notice suggests that). B and C stay
set aside.

**Revisit if:** S1.7.5's next run still doesn't bring up prompts more
than once: B next, from a recording of the owner's play.

---

## 2026-11-26 - The stuck rule: share of the screen changed, under 10% for 3 moves

**Status:** Accepted

**Context:** F1.7's design (S1.7.4). The reaching-objectives decision
(2026-11-25) chose a "stuck" rule in the agent loop, and left how to
define stuck to the design. In the 2026-11-26 five-game run, Silksong's
agent pushed against a wall for about a minute, alternating stick right,
A, X and up-right, while its stated aim changed. Measured on saved runs
(`spikes/F1.7-frame-change/measure.py`, no model calls, $0): consecutive
gameplay screenshots shrunk to grey 128 x 80, share of pixels whose
brightness moved by more than 16 of 255. At Silksong's wall each move
changed 0.1-7.7%, for 7 steps in a row, twice. Moving changed 17-65% in
Silksong and at least 9% in the 3D games, across 184 pairs from 6
sessions.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Same action repeated 3 times (simplest) | No image work | Misses Silksong's wall: the agent alternated actions while stuck | $0 |
| Screen change: the last 3 moves (not waits) between gameplay screenshots each changed under 10% | Measured: fires only at Silksong's two stuck stretches, no false alarms in 184 pairs; a pure function F2.3 can reuse | Misses 3D games whose camera sways (South of Midnight's circle: 23-45% per press); a threshold that may not suit every game | $0, a few dozen prompt tokens when it fires |
| The model reports "stuck" itself (a reply field) | Almost no code | The model already sees its last 5 steps and didn't notice for 7 steps in Silksong | A few output tokens per step |

**Decision:** Screen change. Stuck when the last 3 actions in play were
all moves (anything but a wait), each between two "gameplay"
screenshots, and each changed under 10% of the shrunk grey screen. The
next prompt then says the agent seems stuck, lists the 3 actions, and asks
it to try something different or abandon its target. The notice repeats
each step until the screen changes, and it's advice, not forced.

**Why:** The owner's call, following the recommendation: it's the only
option that catches the stuck case actually seen, and the measurement
showed no false alarms in normal play.

**Trade-offs accepted:** It doesn't catch a stuck agent in a 3D game
whose camera keeps moving; the per-game hint (S1.7.2) and the kept target
cover the case seen there. The threshold comes from 5 games.

**Revisit if:** S1.7.5 or later runs show false "stuck" notices (for
example while reading dialogue), or a stuck stretch the rule missed. Rerun
the measuring spike on the new runs first.

---

## 2026-11-25 - Reaching objectives: per-game hints and a "stuck" rule

**Status:** Accepted

**Context:** S1.4.7 (Phase 2): after S1.4.6 the agent saw objective
markers and walked toward them, but didn't reliably reach them: in South
of Midnight it stopped short of a circle marker and pressed A, X and Y
with no prompt showing, then wandered. The owner wants it to find and use
objectives per game (for example, walk to the circle until a "Y" prompt
appears, then press it) and not get stuck. Phase 2 runs 3-5 different
games, which show objectives differently.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| A. Optional per-game text hints in `games.toml`, added to the play prompt | Smallest; no extra cost; the owner writes a hint in plain words; works for any game | Only as good as the model's eyes and steering; a hint per game to write | 1-2 h |
| B. A plus a per-game folder of example screenshots sent with each play step | The model sees exactly what to look for | More tokens every call (about +$0.05-0.15 a game unless cached); screenshots to pick and keep local; may look for that exact object | Half a day |
| C. A "stuck" rule in the agent loop: notice the same action failing or the screen not changing, and tell the model to try something else; keep a current target across steps | Fixes wandering and repeating for every game; no extra cost | Agent-loop code; "stuck" needs a careful definition | About a day |
| D. More thinking while playing | Better judgement, no new mechanism | About 2-4 times the cost per play step, slower steps; doesn't teach what a marker looks like | 1 h plus runs |

**Decision:** A and C: optional per-game text hints, plus a stuck rule
and a target kept across steps in the agent loop. Before building,
replay saved screenshots from `runs/20261125-135155/` (the frames at the
circle marker) to the model offline, with and without the hint, to check
the hint changes what it does.

**Why:** The owner's call, following the recommendation. The riskiest
assumption is that the agent fails for not knowing what objectives look
like; in the run it saw them and failed at getting close and facing them,
which hints alone may not fix but a stuck rule addresses, for every game.

**Trade-offs accepted:** A day of agent-loop work rather than an hour. A
hint to write for each game. Example screenshots (B) and more thinking (D)
are set aside: B if the replay shows the model doesn't recognise the
markers, D if play still looks aimless after A and C.

**Revisit if:** The offline replay shows the hint makes no difference, or
a real run with A and C still doesn't reach objectives.

---

## 2026-11-25 - Lighter video encoding, and video lag recorded

**Status:** Accepted

**Context:** B5: in real gameplay of South of Midnight the video fell up
to 16.5 s behind the run log. Measured (`spikes/B5-video-lag/run_fake.py
--real`): grabbing and converting each frame stayed at about 6 ms, but
writing it to ffmpeg took 36-89 ms in stretches, so ffmpeg was taking
about 11 frames a second. `nvidia-smi` showed the NVENC engine at 1-3%
while the game held the GPU's cores at 97-100%: ffmpeg's GPU route waits
for the busy GPU, not for encoder capacity.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Lighter NVENC (720p, fastest preset, 4 Mbit/s) and a record of each lag stretch in the run log | Small change; files about half the size; the report says when the video runs late | Still stalls while the game holds the GPU (one stretch of 20.1 s, up to 7.8 s, in the check run) | $0 |
| CPU encoding (libx264, fastest preset, 720p) | Stays off the busy GPU | Competes with the game for CPU (NVR3); unverified | $0, one more real run to check |
| Each frame carries its capture time (variable frame rate) | Never drifts, whatever the load | Bigger rework, likely a new dependency (PyAV) | $0 |

**Decision:** Record at up to 1280 x 720 with NVENC's fastest preset (p1)
at 4 Mbit/s, and record each stretch where the video runs more than 1 s
behind as a `video_lag` issue in the run log (listed in the report; it
doesn't change the verdict). B5 stays open, partly fixed.

**Why:** The owner's calls: the lighter NVENC with the lag record first;
then, after the check run still lagged once, ship it rather than try CPU
encoding now.

**Trade-offs accepted:** The video can still run late while the game holds
the GPU, flagged rather than prevented. Videos are 720p, not 1080p.

**Revisit if:** Lag stretches show up in most runs or matter for the
demo: try CPU encoding next (one real run to verify), then timestamps.

---

## 2026-11-25 - Play with purpose: prompt and notes, thinking stays low

**Status:** Accepted

**Context:** S1.4.6: in the first F1.4 run the agent wandered after its
first interaction and ignored the game's objective markers. The story
changes the "play" prompt and adds notes the model can carry between
steps. The question was whether to also raise the model's thinking level
while playing, which costs more and slows each step.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Keep thinking low; change the prompt and add notes | No change to cost or speed; the wandering may be the prompt's fault | Play may still look aimless | $0 more per run |
| Medium thinking while playing (low for menus) | Likely more purposeful play | More output tokens per play step, fewer steps in 3 minutes | More per run, unmeasured |
| Make the level a setting; measure both in two real runs | Decided on evidence | A setting to keep; two real runs | About $0.30-0.50 once |

**Decision:** Thinking stays low on every step. The "play" prompt and the
notes are the change; the AC3 run shows whether that's enough.

**Why:** The owner's call, following the recommendation: try the cheap
fix first.

**Trade-offs accepted:** If the play still wanders, a second change (and
cost) follows.

**Revisit if:** The AC3 run, or later runs, still look aimless.

---

## 2026-11-25 - Closing the game when the tester is killed: a kill-on-close job

**Status:** Accepted

**Context:** S1.5.3: when the tester is killed outright (Task Manager,
closing its console, an external kill), its own cleanup never runs and the
game it launched is left running. Seen 2026-11-24 with South of Midnight.
Command launches are already in a job object (decisions 2026-11-24,
tracking a command launch), but its handle was closed once the window was
found; Game Pass games are started by Windows outside the tester.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| A kill-on-close job for every launch, its handle kept for the session; Game Pass game processes added to it as they're found | One mechanism for both launch kinds; Windows does the cleanup however the tester dies; proven on South of Midnight by a spike | A kill in the seconds before a Game Pass game's process exists leaves it running | $0 |
| The same, plus the next run closes a game a previous run left (a marker file with its process ID and start time) | Covers that gap | More code and a file to manage | $0 |
| A helper process that outlives the tester and closes the game when the tester dies | No job objects | Another process to start, keep alive and test | $0 |

**Decision:** Every launch gets a job object with "kill on job close".
Command launches put the game in it before it runs; Game Pass launches
add each game process to it as soon as the launcher finds it. The handle
stays open for the session and `close()` closes it last.

**Why:** The owner's call, following the recommendation: the simplest
option, and the operating system guarantees the cleanup.

**Trade-offs accepted:** The short gap before a Game Pass game's process
appears. A test that launches a game and never closes it has the game
ended when the test run's process exits.

**Revisit if:** A game refuses to be added to a job, or leftovers from
that gap turn up in practice.

---

## 2026-11-25 - Hangs by our own ping, still 30 s to recover

**Status:** Accepted

**Context:** B6: `IsHungAppWindow`, chosen in "Hangs: Windows' own check,
30 s to recover", called South of Midnight hung at its title screen while
it rendered about 230 FPS, kept its normal title, and answered every
`WM_NULL` sent to it within 1 s. A run with the fake model stopped with a
false "stopped: hang". The 30 s recovery limit isn't in question.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Our own ping: `WM_NULL` through `SendMessageTimeout`, 0.5 s timeout, twice a second; unanswered for 5 s in a row is a hang | Tests what a hang is (the window can't handle messages); South of Midnight answers every ping; the start is the first unanswered ping | A message to the game's window twice a second; a game handling messages less than every 0.5 s for 5 s would count as hung | $0 |
| Both: hung only when `IsHungAppWindow` says so and the ping goes unanswered | Same result for this game | Two checks to keep and explain; the start is still inferred | $0 |

**Decision:** Hangs are detected with our own ping. Twice a second the
watchdog sends the game's window `WM_NULL` with a 0.5 s timeout (not
`SMTO_ABORTIFHUNG`, which asks Windows' own check). A window that doesn't
answer for 5 s in a row is hung, from the first unanswered ping; it gets
30 s to recover, as before.

**Why:** The owner's call, following the recommendation: the ping tests
what a hang actually is, and it's the option the earlier decision kept in
reserve for exactly this.

**Trade-offs accepted:** A little message traffic to the game's window.
A game that takes messages only every half second or slower for 5 s would
be reported as hung.

**Revisit if:** A game that's playing normally fails pings for 5 s, or a
real hang answers them.

---

## 2026-11-25 - Hangs: Windows' own check, 30 s to recover

**Status:** Superseded by [2026-11-25 - Hangs by our own ping, still 30 s to recover](#2026-11-25---hangs-by-our-own-ping-still-30-s-to-recover) (the detection; the 30 s limit stands)

**Context:** F2.1 must notice when a game stops responding (S2.1.2: 5 s
or more is a hang, less is nothing) and end that game (Done when). Some
games stop responding for several seconds while loading or compiling
shaders, then carry on.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Detect: `IsHungAppWindow`, polled twice a second | Windows' own "(Not Responding)", its 5 s threshold matches S2.1.2; one call | Start time inferred (first hung reading minus 5 s); threshold not ours to change | $0 |
| Detect: our own ping (`SendMessageTimeout` with a no-op message every second) | Precise start; threshold under our control | More code; more traffic to the game's window | $0 |
| After a hang: wait up to 30 s for recovery, then stop | Real durations; a loading stall doesn't end the test | A game hung for good runs 35 s longer | $0 |
| After a hang: stop at once | Simplest | A 6 s loading stall ends the test; the duration means little | $0 |
| After a hang: never stop | Every hang measured | A game hung for good sits until the menu timeout or play time ends | $0 |

**Decision:** Hangs are detected with `IsHungAppWindow` every 0.5 s; a
hang starts 5 s before the first hung reading. Once seen, a hang gets
30 s to recover. If it recovers, it's recorded with its duration and play
goes on; if not, it's recorded and the session stops ("stopped: hang").

**Why:** The owner's call on both, following the recommendations: the
same definition of "not responding" a player sees, and no test ended by a
short stall.

**Trade-offs accepted:** A hang's start time is known to about half a
second. A game hung for good is closed 35 s after it stopped responding.
A recovered hang is still a Fail (F3.2's verdict rules).

**Revisit if:** The stand-in or a real game hangs without Windows
reporting it, or recovered hangs make too many Fail verdicts.

---

## 2026-11-25 - Crashes: any exit before the session ends

**Status:** Accepted

**Context:** F2.1 records a crash when a game exits by itself (S2.1.1).
A game can also exit cleanly before the session ends, for example if the
agent picks "Quit to desktop" in a menu.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Any exit before the session ends is a crash, with its exit code | Simplest; what S2.1.1 AC1 says; the exit code shows a clean exit | A clean quit is a Fail | $0 |
| Exit code 0 is "game exited", not a crash | A clean quit is Inconclusive, not Fail | A new outcome; S2.1.1 and the report change | $0 |

**Decision:** Any exit of the game's process before the session ends is a
`crash` issue carrying the exit code, and stops the session ("stopped:
crash").

**Why:** The owner's call, following the recommendation: one rule, no
change to the criteria or the report, and the exit code is in the run
log for anyone checking.

**Trade-offs accepted:** A game the agent quits cleanly is reported as a
crash (Fail).

**Revisit if:** Clean quits by the agent turn up in real runs and confuse
the verdict.

---

## 2026-11-25 - FPS numbers: chart the session, judge the play period

**Status:** Accepted

**Context:** F2.2 turns frame times into the report's FPS numbers and
warnings (S2.2.2). Loading screens and menus often run slowly, the
Done-when check compares against the Xbox Game Bar overlay for the play
period, and the unit tests need exact definitions.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Chart the whole session; numbers and warnings for the play period only | Chart shows loading too; no warnings from loading screens; matches Done when | Two time ranges to explain | $0 |
| Everything over the whole session | Simplest | Loading-screen dips become frame drops | $0 |
| Measure the play period only | No pre-gameplay data at all | Chart starts late; loading problems unseen | $0 |
| FPS floor fixed at 30 / per-game `fps_floor` in the config | Fixed: no config change / Per game: tunable | Fixed: one floor for all / Per game: config and meta change | $0 |
| 1% low = 1000 / 99th-percentile frame time / 1000 / mean of the slowest 1% | Percentile: simple, not skewed by one huge frame / Mean: weighs extreme frames | Percentile: ignores how bad the worst are / Mean: one hitch moves it | $0 |
| Stutters: one issue per second / one issue per frame | Per second: a rough patch doesn't flood the list / Per frame: exactly the criterion | Per second: frames merged in the list (the summary still counts each) / Per frame: hundreds of rows | $0 |

**Decision:** FPS per second for the whole session; average, 1% low,
stutter count and the frame-drop and stutter warnings for the play period
only. The floor is fixed at 30, one constant shared with the report. 1% low
is 1000 / the 99th-percentile frame time by nearest rank. Stutters (frames
over 50 ms) are each counted in the summary, and listed as one issue per
second with their count.

**Why:** The owner's call on each, following the recommendations: fewest
false warnings, nothing new in the config, and definitions simple enough
to check by hand.

**Trade-offs accepted:** One floor for every game. The issue list groups
stutters. 1% low says nothing about frames beyond the 99th percentile.

**Revisit if:** A game needs a different floor, or the 1% low disagrees
with the Game Bar overlay or other tools enough to confuse.

---

## 2026-11-25 - Frame times: PresentMon console from winget, with Performance Log Users

**Status:** Accepted

**Context:** F2.2 needs the time of each frame the game presents, close
enough that the average is within 10% of the Xbox Game Bar overlay
(F2.2 Done when) and within 5% on the stand-in game (S2.2.1 AC1).
PresentMon isn't installed. Reading present events needs admin rights or
membership in Performance Log Users. The tester runs unelevated and
unattended, and the owner's account isn't in that group. AGENTS.md: the
owner installs outside programs; the agent doesn't.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| PresentMon console (Intel, open source, MIT) | Per-present times from the same Windows events the Game Bar reads; used by FrameView and CapFrameX; CSV with QPC timestamps | An outside program to install; needs tracing permission | $0 |
| Frame arrivals from the existing window capture | Nothing to install; no permission | Measures what Windows composites, not the game's presents; a still scene reads as 0 FPS; skewed by our own capture | $0 |
| Read the present events directly in Python | No outside program | Same permission; much more code to parse events correctly | $0 |
| Install: `winget install Intel.PresentMon.Console --version 2.6.0.0` / exe in a git-ignored `tools/` | winget: console only, on PATH, pinned / tools/: nothing system-wide | winget: a system install / tools/: manual download per PC | $0 |
| Permission: join Performance Log Users / run the tester as admin / `--restart_as_admin` | Group: unelevated and unattended / Admin: no group change / Restart: per-run consent | Group: account can run performance traces / Admin: Game Pass launches from an elevated process can misbehave / Restart: a UAC prompt every run | $0 |

**Decision:** PresentMon console 2.6.0.0, installed by the owner with
`winget install Intel.PresentMon.Console --version 2.6.0.0` (console only:
no service, no overlay). The tester finds `presentmon` on PATH. The owner's
account joins Performance Log Users once (`net localgroup "Performance Log
Users" <account> /add` from an admin terminal, then sign out and in). Frame
time is `MsBetweenPresents`, with `--qpc_time_ms` timestamps on the run
log's clock.

**Why:** The only option that measures what the game presents, as the
Game Bar does, without new Python code to parse trace events. It keeps the
tester unelevated and unattended. The owner's call on all three.

**Trade-offs accepted:** An outside program and a group membership on the
PC. Not reproducible from `uv.lock` alone; the version is pinned here
instead. Without either, runs carry on with "FPS not recorded".

**Revisit if:** PresentMon can't see the Phase 1 game's frames, its cost
breaks NFR3, or winget's package changes what it installs.

---

## 2026-11-24 - Report: one HTML file written by Python, run-log formats fixed now, built every run

**Status:** Accepted

**Context:** Each run needs `report.html` (F3.2): verdicts, the video
with the agent's decisions beside it, an issue list that seeks the video,
and an FPS chart. It must work offline and meet WCAG 2.2 AA (NFR5). The
FPS data (F2.2) and the crash and hang issues (F2.1) aren't built yet,
but the report reads them.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Python writes one HTML file: inline CSS, a little JavaScript, inline SVG chart; standard-library templates | No dependency; one file that works offline; full control over accessibility | The page's HTML lives in Python strings | $0 |
| Jinja2 templates | The page in its own template file, easier to edit | A new dependency for one page | $0 |
| A bundled JavaScript chart library | Richer, interactive chart | More files to ship and keep offline; still needs a text alternative | $0 |
| Fix the FPS and issue formats now; test against sample run logs | The report is built now; F2.1 and F2.2 have a clear target | Formats chosen before their producers exist | $0 |
| Leave FPS to F2.2 | Simpler F3.2 | The report changes again later; criteria reworded | $0 |
| Build F2.1 and F2.2 first | Real data from the start | The demo's centrepiece waits longest | $0 |
| Built at the end of every run, plus a rebuild command | Reports for every ending (S3.2.2 AC4); old runs can be refreshed | One more entry point | $0 |
| Only at the end of a run | Simpler | Old reports can't be refreshed | $0 |

**Decision:** `report.py` writes one self-contained `report.html`;
everything from the run log is HTML-escaped. The run log formats for F2.1
and F2.2 are fixed in `docs/design/F3.2.md` (FPS lines per second, an FPS
summary in the result line, issue kinds: crash, hang, freeze = Fail;
frame_drop, stutter, black_screen = Warning). The run command builds the
report however the run ends; `python -m game_smoke_tester.report
<run folder>` rebuilds it.

**Why:** The simplest that meets every criterion, works offline, and lets
the report come before the data features. The owner's call.

**Trade-offs accepted:** HTML in Python strings; the FPS and issue
formats are set before F2.1 and F2.2 are designed.

**Revisit if:** the page grows beyond what string templates keep
readable, or F2.1 or F2.2 needs a different format.

---

## 2026-11-24 - Video: H.264 MP4 at 30 fps up to 1080p, from the window capture, through imageio-ffmpeg

**Status:** Superseded in part by [2026-11-25 - Lighter video encoding, and video lag recorded](#2026-11-25---lighter-video-encoding-and-video-lag-recorded) (the size and NVENC settings; the rest stands)

**Context:** Each game session needs a video (F3.1) that the report
(F3.2) plays in a browser beside the agent's decisions, so it has to be
H.264 in an MP4. ffmpeg isn't installed. The PC has an NVIDIA RTX 4060
Laptop GPU (hardware H.264 encoding) and an i9-14900HX. NFR3 limits the
tester's cost to the game's frame rate to 10%.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| ffmpeg from the `imageio-ffmpeg` package (0.8.1, 2026-11-03, Windows wheels) | Ships `ffmpeg.exe` inside the venv; pinned in `uv.lock`; no installer | Its build's encoders aren't known until checked; NVENC may be missing | $0 |
| `winget install Gyan.FFmpeg` by the owner | Full build with every encoder | System-wide install by hand; version not pinned | $0 |
| A static ffmpeg zip in a git-ignored `tools/` | No installer | Manual download per PC; no pin | $0 |
| Frames from the existing window capture, piped to ffmpeg | Only the game window; works if covered; matches the screenshots | CPU to copy, scale and convert each frame | $0 |
| ffmpeg's own `ddagrab` screen capture | All on the GPU: the cheapest | Records whatever is on screen there; the game must stay uncovered | $0 |
| 30 fps up to 1080p / 15 fps up to 720p / 60 fps up to 1080p | 30: smooth enough to judge stutter / 15: cheapest / 60: matches many games | 30: moderate cost / 15: stutter hard to see / 60: double the cost | $0 |

**Decision:** `imageio-ffmpeg`'s ffmpeg; frames from the window capture
(raised to 30 fps), scaled to fit 1920 × 1080 and converted to YUV 4:2:0
before the pipe; H.264 with `h264_nvenc` if the build has it, else
`libx264` `ultrafast`; fragmented MP4 so a cut-short video still plays;
30 fps constant frame rate tied to wall time; no audio.

**Why:** No installer and a pinned version; the video shows only the
game and lines up with the screenshots and the run log. The owner's call
on all three.

**Trade-offs accepted:** CPU work per frame in the tester's process;
NVENC unconfirmed until the package is added; frames repeated if the
writer falls behind.

**Revisit if:** NFR3's measurement (F2.2) shows recording costs the game
more than 10%, or the bundled build lacks a usable H.264 encoder.

---

## 2026-11-24 - Run command: run folder per run, exit codes, a fake model injected in tests

**Status:** Accepted

**Context:** The run command (F1.5) ties the parts together. Three choices
outlast it: how a run's files are laid out (the video and report features,
F3.1 and F3.2, and multi-game runs, F1.6, build on it), what the exit code
means, and how the end-to-end tests swap in a fake model.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Run folder `runs/<time>/` with `tester.log`, `report.html` and a subfolder per game (`1-<slug>/`) | One report per run, as Phase 2 needs; each game's files together | One level deeper than one game needs | $0 |
| A folder per game (`runs/<time>-<slug>/`), as the F1.4 manual run did | Simplest for one game | No single place for a multi-game report | $0 |
| Exit 0 when the run finished; 1 when it couldn't start or the tester broke; 130 on Ctrl+C | A game's crash is a result, not a tool failure; matches S1.5.1 AC1 | Scripts must read the report to see game failures | $0 |
| Also exit non-zero when any game failed | Handy in scripts | A found problem looks like the tool failing | $0 |
| Fake model injected in-process: `main(argv, make_decider=...)` | Product code knows nothing of fakes; the rest of the run is real | The tests don't go through the command line itself | $0 |
| A hidden `--fake-model` option | Tests run the real command line | The product ships test-only code | $0 |

**Decision:** A folder per run with a subfolder per game; exit codes 0,
1 and 130 as above; the e2e tests call `main()` with a fake
`make_decider`.

**Why:** Each is the simplest that fits Phase 2. The owner's call.

**Trade-offs accepted:** The command line itself (argument parsing) is
covered by the e2e tests calling `main()` with arguments, not by starting
a new process.

**Revisit if:** the tester is run from CI or scripts that need game
failures in the exit code.

---

## 2026-11-24 - Vision model: Gemini 3.8 Flash through google-genai

**Status:** Superseded by [2026-11-30 - Vision model: Gemini 4 Hydrogen](#2026-11-30---vision-model-gemini-4-hydrogen) (the model; `google-genai` stands)

**Context:** The agent (F1.4) sends a screenshot each step and needs back
a screen type, a reason and one controller action. The stack decision
approved the `anthropic` SDK for this, but no model was chosen and no
Claude API key exists. A Claude subscription doesn't include API access.
The owner has a prepaid Gemini API balance. Each game is about 160 steps
(about 2,500 tokens in and 150 out each).

**Options considered:** (Google's prices, read on 2026-11-24 from
aistudio.google.com/docs/pricing, partly summarised by the fetch tool;
Anthropic's from its model table)

| Option | Pros | Cons | Cost |
|---|---|---|---|
| `gemini-3.8-flash` (Stable) | Prepaid balance already there and a hard spend ceiling; newest stable Flash | New dependency (`google-genai`); image input not stated on Google's page | $0.75 / $3.75 per M tokens to 31 Dec 2026, then $1.50 / $7.50: about $0.40, then $0.80, a game |
| `gemini-3.5-flash-lite` (Stable) | Cheapest | Weaker at menus and play | $0.30 / $2.50: about $0.15 a game |
| `gemini-4-hydrogen` | Newer generation | Stage not stated on Google's page | $1.50 / $7.50: about $0.80 a game |
| Claude Haiku 5.5 / Sonnet 5.5 (`anthropic`, already approved) | Already in the stack decision | Needs a new Console API key and spend limit | About $0.05 / $1 a game |
| Compare Gemini and Claude in a spike first | Picks on evidence | Needs both keys; more work before F1.4 | A few cents |

**Decision:** `gemini-3.8-flash` through Google's `google-genai` SDK
(3.6.1, released 2026-11-18, checked on PyPI 2026-11-24), structured JSON
output, thinking kept low, output capped at 1,024 tokens. The key comes
from `GEMINI_API_KEY`. The cost cap prices calls at the 2027 rates. This
replaces the `anthropic` line of *Language and stack* (2026-11-24); the
rest of that entry stands.

**Why:** Uses the owner's prepaid balance, which also caps spending, on
the model the owner asked for. The owner's call.

**Trade-offs accepted:** A tool built with Claude Code runs on Gemini.
Prices double on 1 January 2027. Image input is confirmed only by S1.4.2
AC4's real call.

**Revisit if:** S1.4.2 AC4 fails, the agent can't get through South of
Midnight's menus, or the prices change again.

---

## 2026-11-24 - The controller doesn't report its XInput slot

**Status:** Accepted

**Context:** The F1.3 design gave `Controller` an `xinput_index` property,
read from ViGEm (`vigem_target_x360_get_user_index`), for tests and logs.
Building S1.3.2 showed it's wrong: with two virtual pads plugged in, ViGEm
reported slot 0 for both, though pressing buttons showed the second in
slot 1. The Xbox app's GameInput services on this PC also add an XInput
controller from time to time, so "the slot that appeared" isn't reliable
either.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Remove `xinput_index`; tests find the slot themselves by a marker (both triggers pulled) | Simplest product code; the tester doesn't need the slot, since games read any | The run log won't say which slot the pad used | $0 |
| Keep `xinput_index`, worked out by the tester from what appears on plug-in | Plug-in confirmed end to end | The product grows an XInput reader only tests and logs use; still fooled by other software adding controllers | $0 |
| Keep ViGEm's answer | No change | Wrong whenever another controller is present | $0 |

**Decision:** Remove `xinput_index`. Tests find the pad's slot in
`tests/xinput.py` by pulling both triggers (re-sent until seen, since
input sent before Windows has set a new pad up is lost) and looking for
the slot that reads them.

**Why:** Nothing in the tester needs the slot. The owner's call.

**Trade-offs accepted:** No slot in the run log.

**Revisit if:** a feature needs to read the virtual pad back at run time.

---

## 2026-11-24 - Controller lifetime: plugged in once per run

**Status:** Accepted

**Context:** The virtual controller (F1.3) has to be plugged in while the
agent plays. The spike (S1.1.1) showed South of Midnight putting up
"reconnect game controller" when the pad was unplugged mid-game. Phase 2
runs 3 to 5 games in a row.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Once per run: plugged in before the first game launches, unplugged when the run ends | No reconnect prompt; games that only look for pads at startup see it; one plug-in (and one chance of a first-time failure) per run | Inputs must be released between games (S1.6.2 already asks for that) | $0 |
| Once per game: plugged in when the window is found, unplugged before closing | Each game starts with a fresh pad | Reconnect prompts; some games ignore pads plugged in after startup; more plug-ins to fail | $0 |

**Decision:** Once per run. The run command (F1.5) holds the `Controller`
for the whole run; inputs are released between games.

**Why:** It avoids the prompt the spike saw and is the owner's call.

**Trade-offs accepted:** A pad stays plugged in while games are launched
and closed.

**Revisit if:** a game misbehaves with a pad already present at launch.

---

## 2026-11-24 - Controller actions: one Action record, 8 directions, no Guide button

**Status:** Accepted

**Context:** The agent loop (F1.4) turns the vision model's reply into
controller input. The interface between them (architecture: "an action")
and what it may contain shape the model's prompt, the checks (S1.3.1 AC2)
and the run log.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| One `Action` record (`kind`, `button`, `stick`, `direction`, `duration_s`) and `perform(action)` | The model's reply parses straight into it; checked in one place; logged as-is | Fields that only some kinds use | $0 |
| Separate methods (`press`, `hold`, `push_stick`, `wait`) | Reads naturally in code | The agent needs its own mapping from replies to calls, and logging another shape | $0 |

Stick directions: 8 named directions at full tilt (chosen) over 4
(clumsy for movement) or free x/y values (the model picks numbers, and
"unknown direction" becomes a range check). Buttons: everything except
Guide (chosen), over a menu-only set (no triggers or bumpers for play) or
the full pad (Guide opens Xbox Game Bar and can take the agent out of the
game).

**Decision:** `Action` with kinds press, hold, stick and wait; sticks left
and right; directions up, down, left, right and the four diagonals; buttons
A, B, X, Y, LB, RB, LT, RT (pulled fully), Start, Back, the two stick
clicks and the D-pad. Durations above 0 and at most 10 s; a press is a
0.15 s tap. Each kind takes exactly its own fields.

**Why:** The simplest shape for the model and the log; diagonals matter in
play; Guide is the one button that can leave the game. The owner's call.

**Trade-offs accepted:** No partial tilts or partial trigger pulls; no
two inputs at once (a button while moving).

**Revisit if:** the agent needs to move and press at the same time, or
finer control, to get through a game.

---

## 2026-11-24 - Tracking a command launch with a job object

**Status:** Accepted

**Context:** The F1.2 design found a command launch's processes by
following parent process IDs from the launched process. Building S1.2.2
showed the gap: the venv's `python.exe` is a launcher that starts the real
Python as a second process, so the stand-in game's `--via-helper` mode
makes a chain whose middle link exits at once. Once it's gone, the game
can't be traced back, so its window isn't found and a timed-out launch
leaves orphans running. App ID launches aren't affected: they find the game
by exe name.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Remember processes across polls, and have the stand-in's helper wait 2 s | About 5 lines | Timing-dependent, so tests could fail at random; a launcher that exits at once still loses its game | $0 |
| A Windows job object: start the command paused, put it in a job, resume it | Deterministic: every descendant joins the job, even through launchers that exit; the job lists exactly what to end | About 40 lines of `ctypes`; a new technique in the code | $0 |
| Drop the helper case for commands | No new code | Leaves the orphan bug in timeout cleanup; the stand-in can't act like `GameLaunchHelper.exe` | $0 |

**Decision:** A job object for command launches (`CreateJobObjectW`,
`AssignProcessToJobObject` while the process is paused,
`QueryInformationJobObject` for the list). The job only lists processes;
closing its handle doesn't end them.

**Why:** A test that fails at random is a bug under the standard, and the
job makes "nothing it started is left running" reliable. The owner's call.

**Trade-offs accepted:** More `ctypes` code in `launcher.py`.

**Revisit if:** a game needs to break away from the job, or job objects
get in the way of something else the tester does.

---

## 2026-11-24 - Stand-in game: pygame-ce, built in S1.2.2

**Status:** Accepted

**Context:** Most automated tests run against a stand-in game (see
`docs/requirements.md`), but no story builds it. F1.2's integration tests
are the first to need it. Later it has to react to controller input
(F1.3), render at a known frame rate that the frame-time tool can measure
(F2.2), and freeze or go black on demand (F2.3).

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| `pygame-ce`, a test helper started in S1.2.2 and grown by later features | One stand-in for every feature; draws through Direct3D, so the frame-time tool can see its frames; reads controllers | A new dev dependency | $0 |
| `tkinter` now, replaced later | Standard library; enough for F1.2 | Can't render frames the frame-time tool sees or read the controller well, so it gets thrown away at F1.3 or F2.2 | $0 |
| `pygame-ce` as its own new story before S1.2.2 | The tests' foundation tracked separately | One more story for a test helper | $0 |

**Decision:** `tests/stand_in_game.py`, built with `pygame-ce` 2.5.8 as a
dev dependency, started in S1.2.2 with only what F1.2's tests need.

**Why:** One stand-in that grows with the features, and the owner's call
to keep it inside S1.2.2.

**Checked:** PyPI JSON API on 2026-11-24: `pygame-ce` 2.5.8, released
2026-08-09, Windows wheels for Python 3.10-3.15 (3.14 included); the
maintained community fork of pygame (`pygame-community/pygame-ce`).

**Trade-offs accepted:** A dev dependency, and S1.2.2 is a little bigger.

**Revisit if:** `pygame-ce`'s frames aren't visible to the frame-time tool
(F2.2).

---

## 2026-11-24 - Launching Game Pass games: shell:AppsFolder and a process name

**Status:** Accepted

**Context:** F1.2 has to start PC Game Pass games and find the game's own
process and window. Store games can't be started from their exe: they need
the package identity Windows gives them when launched by app ID. On this
PC, South of Midnight's app ID
(`Microsoft.XGSMidnight_8wekyb3d8bbwe!AppUE4GameShipping`, from
`Get-StartApps`) runs `GameLaunchHelper.exe`, which then starts the real
game, `SouthOfMidnight.exe` (named in the package's `MicrosoftGame.config`).
So whatever starts the game, the process it starts isn't the game.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| `explorer.exe shell:AppsFolder\<app ID>`, and the config names the game's exe | Simplest; it's how the Start menu launches; no dependency | No process ID back, so the game is found by name; the owner looks up each game's exe once | $0 |
| `IApplicationActivationManager` (COM) to launch | Returns a process ID | Needs `comtypes` or a lot of `ctypes`; the ID is the launch helper's, not the game's | $0 |
| Read the game's exe from its `MicrosoftGame.config` | Nothing for the owner to fill in | Needs the install folder through a PowerShell `Get-AppxPackage` call per game; more code | $0 |

**Decision:** Launch app IDs with `explorer.exe shell:AppsFolder\<app ID>`.
Each such game in the config names its `process` (exe name). The launcher
looks for the game among processes created at or after launch.

**Why:** The fewest moving parts, and the owner's call.

**Trade-offs accepted:** One extra field per game for the owner to fill
in. Matching by name could catch another program with the same exe name;
the design guards against it (see `docs/design/F1.2.md`, Risks).

**Revisit if:** a game's process can't be told apart by name, or looking
up exe names by hand gets tedious across 3 to 5 games (then read
`MicrosoftGame.config`).

---

## 2026-11-24 - Games config format: TOML

**Status:** Accepted

**Context:** The owner lists the games to test in a config file (S1.2.1).
It's edited by hand and read once per run.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| TOML (`games.toml`), read with `tomllib` | Standard library; allows comments; easy to hand-edit | Arrays of tables (`[[games]]`) are new to some people | $0 |
| JSON | Standard library | No comments; fussy to hand-edit | $0 |
| YAML | Readable, allows comments | Needs PyYAML (a new dependency); surprising parsing rules | $0 |

**Decision:** TOML, read with `tomllib`. A commented
`games.example.toml` is committed. Unknown keys are an error.

**Why:** No dependency, and it's the friendliest to edit by hand.

**Trade-offs accepted:** None worth noting.

**Revisit if:** the config needs to be written by a program as well as by
hand.

---

## 2026-11-24 - Formatter, linter and test runner: ruff, pytest, pip-audit

**Status:** Accepted

**Context:** The standard needs a formatter, linter, test runner, coverage
tool and dependency audit, with their exact commands in `AGENTS.md`.
Follows from the language choice below.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| `ruff` (format and lint), `pytest` + `pytest-cov`, `pip-audit`, run through uv | One fast tool for format and lint; pytest is the Python default; all on PyPI, active, released 2026 | None that matter here | $0 |
| `black` + `flake8` + `isort`, `pytest`, `pip-audit` | Long-established | Three tools doing what `ruff` does alone | $0 |

**Decision:** `ruff` 0.17.6 formats and lints (rules E, F, W, I, B, UP,
SIM; line length 100). `pytest` 9.2.0 runs tests, `pytest-cov` 7.1.0
measures coverage, `pip-audit` 2.10.1 audits dependencies. All are dev
dependencies in `pyproject.toml`, locked in `uv.lock`, run with `uv run`.

**Why:** The fewest tools that cover every job.

**Trade-offs accepted:** None worth noting.

**Revisit if:** `ruff`'s formatter disagrees with something the project
needs.

---

## 2026-11-24 - Language and stack: Python 3.14 with uv, windows-capture for screen capture

**Status:** Accepted. Its `anthropic` package is superseded by *Vision model: Gemini 3.8 Flash through google-genai* (2026-11-24).

**Context:** The first significant choice of the project (`/stack`). The
tester glues together a virtual controller, screen capture of a game
window, a vision model, process and window checks, and a report. The
controller spike (S1.1.1) already works in Python with `vgamepad`. Nothing
here needs a browser UI, a game engine or a mobile app.

**Options considered:**

| Option | Pros | Cons | Cost |
|---|---|---|---|
| Python 3.14, managed with uv | The spike already runs in it; every library below has Windows wheels for 3.14; same language as `game-ai-harness`; uv 0.12.15 already on this PC and gives a lock file | Windows APIs only through packages or `ctypes`; `vgamepad` must always build with `VGAMEPAD_SKIP_VIGEMBUS_INSTALL=true` | $0 |
| C# / .NET 9 | First-class Windows APIs; official `Anthropic` NuGet SDK; ViGEm client on NuGet; ships as one `.exe` | .NET SDK not installed; the spike would be thrown away; more code for the same result | $0 |

Screen capture, with Python:

| Option | Pros | Cons | Cost |
|---|---|---|---|
| `windows-capture` 2.0.1 (Windows Graphics Capture) | Captures one window even when it's covered, works with GPU-rendered games (the OBS method) | Callback-based, a little more code; the smallest project of the three (527 GitHub stars) | $0 |
| `dxcam` 0.3.0 (Desktop Duplication) | Very fast full-screen frames | Captures the screen, not a window: the game must be visible and on top | $0 |
| `mss` 10.2.0 (GDI) | Simplest, pure Python | Some games capture as black; the window must be on screen and uncovered | $0 |

**Decision:** Python 3.14 (`requires-python >=3.14`, `.python-version`),
with uv for the environment and the lock file. Libraries, each added by the
story that first needs it:

| Package | For | Checked |
|---|---|---|
| `vgamepad` 0.2.0 | Virtual controller (decision of 2026-11-23) | PyPI: released 2026-10-27, source only; works on 3.14 (S1.1.1) |
| `windows-capture` 2.0.1 | Capturing the game window | PyPI: released 2026-08-08, a Windows wheel for every Python from 3.9 up; GitHub: MIT, not archived, last push 2026-11-14 |
| `anthropic` 2.13.0 | The vision model (Claude) | PyPI: released 2026-11-23, official SDK (`anthropics/anthropic-sdk-python`) |
| `psutil` 7.2.2 | Finding and ending game processes | PyPI: released 2026-01-28, 3.14 Windows wheels |
| `numpy` 2.5.5, `pillow` 13.0.0 | Image handling; freeze and black-screen checks | PyPI: released 2026-11-15 and 2026-10-16, 3.14 Windows wheels |

Checked against the PyPI JSON API (version, release date, Windows wheels)
and the GitHub API (licence, archived, last push) on 2026-11-24.

Not settled here, each to get its own entry in its feature's design: the
Claude model (F1.4, it sets the cost per run), frame timing (F2.2, likely
PresentMon), video encoding (F3.1, likely ffmpeg), and the stand-in game's
library (likely `pygame-ce`).

**Why:** The simplest path to the demo: it builds on a spike that already
works, and every library it needs exists and is maintained. `windows-capture`
is the only capture option that reliably captures one window.

**Trade-offs accepted:** Windows APIs through third-party packages and
`ctypes` rather than directly. `windows-capture` is the least-used of the
three capture libraries; `mss` is the fallback. `pyproject.toml` sets the
`vgamepad` skip variable through uv's `extra-build-variables`, but that is
unproven until `vgamepad` is first added, so the variable is also set in the
shell then.

**Revisit if:** `windows-capture` can't capture a test game, or a needed
Windows API has no usable Python route.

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
