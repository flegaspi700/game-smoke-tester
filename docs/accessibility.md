# Accessibility

The project's user interfaces are the run report, `report.html` (F3.2), and
the control panel's page (F5.1, `game_smoke_tester/panel_page/index.html`).
Target: **WCAG 2.2 level AA** (NFR5), using the standard's "Apps and
websites" checklist (`accessibility.md`). The games under test are other
people's, so the "Games" checklist doesn't apply.

## Checklist for report.html

| Item | How the report meets it | Checked by |
|---|---|---|
| Keyboard | Steps and issues are `<button>`s; the video has the browser's own controls; no custom key handling to get stuck in | Owner, by hand (keyboard only) |
| Visible focus | `:focus-visible` draws a 3 px outline in the focus colour | Owner, by hand |
| Contrast | All text 4.5:1 or more on its background, light and dark (see below) | Calculated |
| Not colour alone | Verdicts are a word plus an icon (✔ ⚠ ✖ ?); the current step is also marked with a bar and `aria-current` | Design |
| Text alternatives | Screenshots have alt text ("Screenshot at 0:12"); the FPS chart has a title and description, and a data table with every value | Tests (S3.2.2, S3.2.3) |
| Labels | No form inputs | Not applicable |
| Zoom | Layout reflows; the video and step list stack under 50rem wide | Owner, by hand (200%) |
| Motion | Step scrolling is instant when "reduce motion" is set; nothing flashes | Design |
| Target size | Buttons are at least 24 px tall | Design |
| Structure | One `<h1>`, an `<h2>` per game, `<h3>` per part; lists are `<ol>`; the steps list is labelled | Tests and design |

Contrast, calculated with the WCAG formula on 2026-11-24 (ratio against
the page background):

| Colour | Light (#ffffff) | Dark (#0d1117) |
|---|---|---|
| Text | 15.8 | 16.0 |
| Muted text | 6.1 | 6.5 |
| Pass | 5.1 | 7.4 |
| Warning | 4.9 | 7.5 |
| Fail | 5.4 | 5.6 |
| Inconclusive | 6.1 | 6.5 |
| Focus outline | 5.2 | 6.1 |

## Checklist for the control panel

The panel uses the report's colours (contrast above), plus a link colour:
5.2:1 light (#0969da), 6.1:1 dark (#4493f8). Recalculated 2026-12-03:
lowest 4.9:1 (Warning, light).

| Item | How the panel meets it | Checked by |
|---|---|---|
| Keyboard | Only links so far (F5.1); no custom key handling | Owner, by hand (keyboard only) |
| Visible focus | `:focus-visible` draws a 3 px outline in the focus colour | Owner, by hand |
| Contrast | As the report's, plus the link colour above | Calculated |
| Not colour alone | Verdicts are a word plus an icon, as in the report | Design |
| Text alternatives | No images yet (F5.3's live screenshots will need alt text) | Design |
| Labels | No form inputs yet (F5.2's Start form will) | Not applicable yet |
| Zoom | Tables scroll sideways inside their own box at 200% | Owner, by hand (200%) |
| Motion | Nothing moves or flashes | Design |
| Target size | Links in table cells, 16 px text with 8 px padding | Owner, by hand |
| Structure | One `<h1>`, an `<h2>` per section; tables with captions and `scope` on header cells; a config problem is a `role="alert"` box | Design |

## Test passes

| Date | Commit | Check | Result | Notes |
|---|---|---|---|---|
| 2026-11-24 | fed57fd | Keyboard only, visible focus, zoom 200%, Narrator | Pass | Owner, on the real and sample reports: Tab through steps and issues, Enter jumps the video, focus always visible, readable at 200%. |
| 2026-11-24 | fed57fd | Contrast | Pass | Calculated for both themes (table above); lowest 4.9:1. |
| 2026-11-25 | ebeb6e4 | Keyboard only, visible focus, zoom 200%, Narrator (Phase 1 recheck) | Pass | Owner, on the Phase 1 exit run's report (`runs/20261125-144708/report.html`): its new video-lag issue entries and 720p video included. |
| 2026-11-30 | 0c37158 | Keyboard only, visible focus, zoom 200%, Narrator (F3.4 recheck) | Pass | Owner, on the rebuilt F1.6 report (`runs/20261126-102003/report.html`): F3.3's results table and F3.4's jump buttons in the FPS tables and clickable charts; each chart labelled by its own ids (B11). |
