# Budget

What this project costs in money and time. Rules: the standard's `cost.md`.
`/report` copies the latest figures into `portfolio.json`.

## Limits

| Limit | Amount |
|---|---|
| Monthly budget | $15 / month (Google AI Studio budget, set by the owner) |
| Total budget | Not set |
| Stop-and-decide threshold | $15 a month: the whole budget (owner, 2026-11-25) |
| Time budget | Not set |

## Recurring costs

| Service | What it's for | Plan | Cost / month | Renews | How to cancel |
|---|---|---|---|---|---|

## One-off costs

| Date | Item | What it's for | Cost |
|---|---|---|---|

## Usage-based costs

Set a spend limit or alert at the provider for each one, at or below the
monthly budget.

| Service | What drives the cost | Where to see usage | Limit or alert at the provider |
|---|---|---|---|
| Gemini API (Google AI Studio), model `gemini-4-hydrogen` (was `gemini-3.8-flash` to 2026-11-30) | One call per agent step. With 3.8 Flash: 21-58 calls a game (median 33), $0.0034 a call, about $0.12 a game; Hydrogen (S1.8.2's first run, 2026-11-30): 75 calls a game at a step every 3.5 s, $0.0054 a call, $0.41 a game. The per-run cap is $3 in `games.toml` since 2026-11-30 (the code's default stays $2) | Google AI Studio usage page; each run's `tester.log` last line and run log result line | $15 a month budget set in Google AI Studio (owner, 2026-11-25) |

## Monthly log

| Month | Budget | Actual | Biggest cost | Notes |
|---|---|---|---|---|
| 2026-11 (to the 25th) | $15 | $1.25 model spend (from run logs) | Real runs of South of Midnight, $0.12-0.19 each | 9 real runs (2026-11-24: $0.24; 2026-11-25: $1.01). Not counted: the occasional `costs_money` test and the first spike calls, a few cents. Time: 14h logged in `docs/session-log.md` (2026-11-23 to 25), plus the Phase 1 close. |
| 2026-11 (to the 30th) | $15 | $3.99 model spend (from run logs and replays) | Multi-game runs: the F1.6 run ($0.784) and three Phase 2 exit runs ($0.436, $0.472, $0.598) | 15 real runs and 2 replays: 24th $0.24, 25th $1.01, 26th $1.15, 30th $1.51, replays $0.09. Not counted: the occasional `costs_money` test, a few cents. Time: about 2.5h on the 26th and a long session on the 30th (`docs/session-log.md`). |
