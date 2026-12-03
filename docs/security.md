# Security

This project's threat model and security setup. The rules are in the
standard's `security.md`; this file records what applies here. Review it at
the end of each phase, and when a change adds a component or a new way in.

## Threat model (lite)

Filled in at the end of Phase 1 (2026-11-25), late: the template was left
blank during the phase. Review it at the end of each phase.

**1. What are we building?** A Windows program that launches PC games,
plays them with a vision model and a virtual Xbox controller, and writes a
report with video, run on the owner's own PC.

**2. What can go wrong?**

| Asset (worth protecting) | Entry point (how it could be reached) | What could go wrong | Likelihood | Impact |
|---|---|---|---|---|
| Gemini API key | Committed to git, written in a log, run output or report, or shown in an error | Someone uses it and runs up a bill | Low | High |
| The owner's money | The agent loop calling the model without end; a key leak | Spend beyond what's intended | Med | Med |
| The owner's PC (processes, games) | The launcher and cleanup ending processes; the tester killed mid-run | Ending the wrong process; a game, PresentMon or the virtual pad left running | Low | Med |
| The owner's PC (system state) | Installing outside programs and drivers (ViGEmBus, PresentMon) and joining Performance Log Users | An installer run without asking (the vgamepad incident, 2026-11-23); a group membership that's more than needed | Med | Med |
| The report and its viewer | The model's reply text (its reasons and notes), shown in `report.html` | Script or markup injected into the report | Low | Low |
| Dependencies | `uv add`, `pip`, packages with build steps | A malicious or vulnerable package; a build step that runs an installer | Low | High |
| The owner's privacy | Screenshots and video of the game, sent to Gemini and kept in `runs/` | The owner's gamertag or other on-screen details shared or kept | Med | Low |

**3. What are we doing about it?**
- **API key:** only in `.env` (git-ignored); passed to the SDK explicitly;
  replaced with `[redacted]` in the run log and `tester.log` before
  anything is written (NFR4, S1.4.5, S1.5.2 tests); never printed.
- **Money:** a per-run cost cap, $2 by default (S1.4.4; NFR1); a $15 a
  month budget set in Google AI Studio (owner, 2026-11-25). The run-wide cap
  across several games is S1.6.3 (Phase 2).
- **Processes:** the launcher ends only the processes of its own launch
  (job objects; Game Pass games by exe name started since launch); never
  `explorer.exe`; a kill-on-close job ends the game and PresentMon if the
  tester dies (S1.5.3); the pad unplugs on every exit (NFR2).
- **System state:** installers only with the owner's say-so (AGENTS.md
  notes; `VGAMEPAD_SKIP_VIGEMBUS_INSTALL`); packages inspected by reading,
  not building; Performance Log Users chosen over running as admin
  (decisions 2026-11-25, frame times).
- **Report:** everything from the run log is HTML-escaped; nothing loads
  from the network (S3.2.2 tests).
- **Dependencies:** each one has a logged decision; `uv.lock` committed;
  `pip-audit` at the end of each phase (NFR4); an outdated check at the
  end of each phase too (`uv tree --outdated --depth 1`, and
  `uv pip list --outdated` for everything installed). An upgrade goes
  through its own PR with the full suite; `vgamepad` stays pinned at
  0.2.0, since its install can launch a driver installer (AGENTS.md).

**4. Did it work?** Checked 2026-11-25 (Phase 1 exit): `pip-audit` found no
known vulnerabilities; the key pattern is in no tracked file and nowhere in
the git history (only the tests' obvious fakes), and the real key is in no
run log, `tester.log` or report under `runs/`; the redaction, escaping,
cleanup and kill-on-close tests pass (271 passed). Outdated check: all 11
direct dependencies current; one indirect one behind (`tenacity` 9.1.4,
9.2.1 out, via `google-genai`), with no known vulnerability: left as is.

Reviewed 2026-11-30 (Phase 2 exit). New in Phase 2: several games per run
(the run-wide cap, S1.6.3), play hints from `games.toml` sent in the
prompt (the owner's own text, at most 500 characters, checked when the
config is read), the results table (escaped like the rest of the report)
and the picture watch (reads the captured picture only). No new entry
point from outside the PC, so the threat model stands. `pip-audit` found
no known vulnerabilities; the key pattern is only in the tests' obvious
fakes, in the files and the git history; the real key is in no run log,
`tester.log`, report or tracked file. Full suite: 392 passed. Outdated
check: one direct dependency behind (`imageio-ffmpeg` 0.8.1, 0.8.2 out),
with no known vulnerability: left as is, an upgrade gets its own PR.

Updated 2026-12-03 (Phase 4, F5.1): the control panel adds a way in, a
local web server (`python -m game_smoke_tester.panel`, FastAPI and
uvicorn, decision 2026-12-03). New row and mitigations:

| Asset (worth protecting) | Entry point (how it could be reached) | What could go wrong | Likelihood | Impact |
|---|---|---|---|---|
| The owner's money, PC and run files | The panel's server on `127.0.0.1:8765`: other PCs on the network, other web pages open in the owner's browser, file paths in requests | Another machine or a web page reads run files or (from F5.2) starts a paid run; a request reads files outside `runs/` | Low | Med |

- Bound to `127.0.0.1` only, on a socket the panel binds itself (S5.1.1
  AC1, tested on the listening socket).
- The page and the reports load nothing from the internet: a
  Content-Security-Policy of `default-src 'self'` (S5.1.1 AC3). FastAPI's
  `/docs` pages, which load scripts from a CDN, are off.
- Files are served from `runs/` only, through Starlette's `StaticFiles`,
  which refuses paths that lead out of it (tested with `..` and its
  encoded forms).
- Names and reasons from files go into the page with `textContent`, never
  as HTML, and links go only to the panel's own `/runs/` addresses.
- F5.1 has no route that changes anything. F5.2's Start and Stop routes get
  the Host and Origin checks in `docs/design/F5.1.md`, so a web page can't
  start a run.
- Built (S5.2.1): every request's Host must be the panel's own address
  (`127.0.0.1:<port>` or `localhost:<port>`), so DNS rebinding gets a 403.
  A `POST` with an Origin must come from the panel's page, so another web
  site, or a sandboxed page (`null`), gets a 403 and nothing starts
  (tested). Start also needs the cost cap confirmed and the API key set,
  and only one run goes at a time. The key itself never reaches the panel's
  answers: it only checks the key is set, and the run process reads it.
- Built (S5.3.2): the run log keeps each step's model reply (at most 4,000
  characters), with the key replaced as in every line. The live feed
  replaces it again in everything it gives, in case an older log has it,
  and the page puts run log text in with `textContent` only, so markup in
  a reply shows as text (tested).

## Personal data

Screenshots of the game window are sent to Gemini (Google AI Studio) with
each model call, and the screenshots and video are kept in `runs/` on this
PC (git-ignored). They can show the owner's Xbox gamertag and anything
else the game puts on screen. Nothing else personal is stored. Deleting a
run's folder deletes its data.

## GitHub setup (GitHub only)

Turning these on is the user's call. Record what's on (checked 2026-11-25;
the repo is private on a free plan):

- [ ] Dependabot alerts: off (free for private repos; the owner can turn it on)
- [ ] Dependabot security updates: off
- [ ] Secret scanning and push protection: off (a paid feature for private repos)
- [ ] `main` protected (PR required, no force pushes): not available on the
      free plan for a private repo. In practice every change goes through
      a PR and nothing is force-pushed.
