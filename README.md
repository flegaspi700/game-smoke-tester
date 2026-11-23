# game-smoke-tester

An AI agent that smoke-tests PC Game Pass games on a Windows PC: it launches each game, gets through the menus and plays briefly with a vision model and a virtual Xbox controller, then reports crashes, freezes and frame drops with video. Built as a proof of concept to demo in interviews.

## How this project is run

It follows the
[PMO project standard](https://github.com/flegaspi700/pmo-project-standardization/tree/v2.3.1/standard):

- [`docs/requirements.md`](docs/requirements.md): the vision, phases,
  epics, features and stories
- [`docs/decisions.md`](docs/decisions.md): design decisions and why
- [`docs/session-log.md`](docs/session-log.md): notes from each working
  session
- [`portfolio.json`](portfolio.json): current status, for the portfolio
  dashboard
- [`AGENTS.md`](AGENTS.md): instructions for AI coding agents
