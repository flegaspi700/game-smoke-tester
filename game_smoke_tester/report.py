"""The run report: one self-contained report.html per run folder.

The run command (run.py) builds it at the end of every run, however it
ended; `uv run python -m game_smoke_tester.report runs/<time>` rebuilds it.
It reads each game's run log (run_log.py) and links the game's video
(recorder.py) and screenshots by relative path, so it works offline.
Everything taken from a run log is HTML-escaped: the model's reasons are
untrusted text. Decisions 2026-11-24 (report); design docs/design/F3.2.md,
which also fixes the run-log formats the watchdogs (F2.1) and frame times
(F2.2) write.

Built for S3.2.1 (verdict), S3.2.2 (the page) and S3.2.3 (steps beside the video);
the results table across games for S3.3.1; the run's spend as the sum of its games for B10;
a recovered hang as a Warning for S3.4.1; "no game issues" for B8; stutter counts for S3.4.2;
jumping the video from the FPS chart and table for S3.4.3; each chart's own ids for B11;
a step's move plan and what was dropped from it for S1.10.3.
"""

import argparse
import json
import logging
import re
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from html import escape
from pathlib import Path

from game_smoke_tester.frame_rate import FPS_FLOOR

FAIL_KINDS = ("crash", "hang", "freeze")
WARNING_KINDS = ("frame_drop", "stutter", "black_screen")
FAIL_OUTCOMES = ("stopped: crash", "stopped: hang")
REPORT_FILE = "report.html"
RUN_LOG_FILE = "run_log.jsonl"
GAME_FOLDER = re.compile(r"^\d+-")
VERDICT_ICONS = {"Pass": "✔", "Warning": "⚠", "Fail": "✖", "Inconclusive": "?"}
NOT_STARTED = ("skipped", "didn't launch")  # outcomes of a game that never ran (S3.3.1 AC2)
RESULT_COLUMNS = (
    "Game",
    "Verdict",
    "Time to gameplay",
    "Average FPS",
    "1% low",
    "Issues",
    "Cost",
)
TESTER_LOG_FILE = "tester.log"
TESTER_LOG_TIME = re.compile(r"^(\d\d):(\d\d):(\d\d) ")  # run.py's datefmt, "%H:%M:%S"
DAY_S = 24 * 60 * 60

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Verdict:
    """One game's verdict: level is "Pass", "Warning", "Fail" or "Inconclusive"."""

    level: str
    reason: str


def verdict(lines: list[dict]) -> Verdict:
    """Work out a game's verdict from its run log lines, in this order:

    no result line: Inconclusive "run incomplete"; a crash, hang or freeze
    (or a watchdog stop): Fail; not played through: Inconclusive with the
    outcome; hangs the game recovered from (S3.4.1), frame drops, stutters
    or black screens: Warning; else Pass.
    """
    results = [line for line in lines if line.get("type") == "result"]
    if not results:
        return Verdict("Inconclusive", "run incomplete")
    outcome = results[-1].get("outcome", "")
    issues = [line for line in lines if line.get("type") == "issue"]

    failures = [i for i in issues if i.get("kind") in FAIL_KINDS and not recovered_hang(i)]
    if failures:
        return Verdict("Fail", describe_issue(failures[0]))
    if outcome in FAIL_OUTCOMES:
        return Verdict("Fail", outcome)
    if outcome != "played":
        return Verdict("Inconclusive", outcome)

    counts = []
    recovered = sum(1 for issue in issues if recovered_hang(issue))
    if recovered:
        counts.append(f"{count_of(recovered, 'hang')} (recovered)")
    warnings = Counter(issue["kind"] for issue in issues if issue.get("kind") in WARNING_KINDS)
    counts += [count_of(warnings[kind], kind) for kind in WARNING_KINDS if warnings[kind]]
    if counts:
        return Verdict("Warning", ", ".join(counts))
    if issues:  # only the tester's own issues, such as video lag (B8)
        return Verdict("Pass", "played the full time with no game issues")
    return Verdict("Pass", "played the full time with no issues")


def recovered_hang(issue: dict) -> bool:
    """A hang the game came back from (S3.4.1). An older hang line with no
    "recovered" field counts as not recovered, so it stays a Fail."""
    return issue.get("kind") == "hang" and issue.get("detail", {}).get("recovered") is True


def describe_issue(issue: dict) -> str:
    """ "hang at 0:40 for 6.5 s", "stutter at 2:21 (3 frames)" from an issue line."""
    text = f"{issue['kind'].replace('_', ' ')} at {clock_time(issue.get('at_s', 0))}"
    detail = issue.get("detail", {})
    duration = detail.get("duration_s")
    if duration is not None:
        text += f" for {duration:g} s"
    frames = detail.get("count", 1)  # a stutter line covers the stutters in one second
    if issue["kind"] == "stutter" and frames > 1:
        text += f" ({frames} frames)"
    return text


def count_of(count: int, kind: str) -> str:
    """ "2 frame drops", "1 stutter"."""
    name = kind.replace("_", " ")
    return f"{count} {name}" + ("s" if count != 1 else "")


def clock_time(seconds: float) -> str:
    """ "1:02" from 62.0 seconds; "4:10:00" from an hour or more (a run's duration)."""
    whole = int(seconds)
    hours, rest = divmod(whole, 3600)
    if hours:
        return f"{hours}:{rest // 60:02}:{rest % 60:02}"
    return f"{whole // 60}:{whole % 60:02}"


@dataclass(frozen=True)
class GameReport:
    """One game's run log, read back, with its folder and verdict."""

    folder: Path
    lines: list[dict]
    verdict: Verdict

    @property
    def name(self) -> str:
        meta = next((line for line in self.lines if line.get("type") == "meta"), {})
        return meta.get("game") or self.folder.name

    @property
    def result(self) -> dict:
        results = self.of_type("result")
        return results[-1] if results else {}

    def of_type(self, kind: str) -> list[dict]:
        return [line for line in self.lines if line.get("type") == kind]


def read_run_log(path: Path) -> list[dict]:
    """The run log's lines, up to the first one that isn't complete JSON (a run cut short)."""
    lines: list[dict] = []
    if not path.exists():
        return lines
    for text in path.read_text(encoding="utf-8").splitlines():
        try:
            lines.append(json.loads(text))
        except json.JSONDecodeError:
            break
    return lines


def read_games(run_folder: Path) -> list[GameReport]:
    """Every game folder (1-<slug>, 2-<slug>...) in run_folder, in order."""
    folders = sorted(
        (f for f in run_folder.iterdir() if f.is_dir() and GAME_FOLDER.match(f.name)),
        key=lambda f: int(f.name.split("-", 1)[0]),
    )
    games = []
    for folder in folders:
        lines = read_run_log(folder / RUN_LOG_FILE)
        games.append(GameReport(folder, lines, verdict(lines)))
    return games


def build_report(run_folder: Path) -> Path:
    """Write run_folder/report.html from the run's game folders; returns its path."""
    run_folder = Path(run_folder)
    games = read_games(run_folder)
    sections = "\n".join(game_section(n, game) for n, game in enumerate(games, start=1))
    # Each result line has that game's own spend (F1.6), so the run's is their sum (B10).
    spent = sum(game.result.get("spent_usd", 0) for game in games)
    table = results_table(games, spent, run_duration_s(run_folder, games)) if games else ""
    meta = next((g.of_type("meta")[0] for g in games if g.of_type("meta")), {})
    started = meta.get("start_time", "")[:19].replace("T", " ")
    tester = meta.get("versions", {}).get("tester", "")
    plural = "s" if len(games) != 1 else ""
    summary = f"{len(games)} game{plural} · model spend ${spent:.3f}"
    if tester:
        summary += f" · tester {tester}"
    summary += f" · run folder {run_folder.name}"
    page = PAGE.format(
        title=escape(f"Smoke test report: {run_folder.name}"),
        heading=escape(f"Smoke test report, {started or run_folder.name}"),
        summary=escape(summary),
        table=table,
        sections=sections or "<p>No games in this run folder.</p>",
        style=STYLE,
        script=SCRIPT,
    )
    path = run_folder / REPORT_FILE
    path.write_text(page, encoding="utf-8")
    log.info("Report: %s", path)
    return path


def results_table(games: list[GameReport], spent_usd: float, duration_s: float | None) -> str:
    """The results across games (S3.3.1): a row per game, each linking to its section,
    then the run's duration and total cost."""
    headers = "".join(f'<th scope="col">{escape(name)}</th>' for name in RESULT_COLUMNS)
    rows = "".join(result_row(number, game) for number, game in enumerate(games, start=1))
    duration = clock_time(duration_s) if duration_s is not None else "not recorded"
    return f"""<div class="table-scroll"><table class="results">
<caption>Results by game</caption>
<thead><tr>{headers}</tr></thead>
<tbody>{rows}</tbody>
<tfoot><tr><th scope="row">Whole run</th><td colspan="5">duration {duration}</td>
<td>${spent_usd:.3f}</td></tr></tfoot>
</table></div>"""


def result_row(number: int, game: GameReport) -> str:
    """One game's row; a game that was skipped or didn't launch shows why instead of numbers."""
    level = game.verdict.level
    name = f'<th scope="row"><a href="#game-{number}">{escape(game.name)}</a></th>'
    verdict_cell = (
        f'<td class="verdict-{level.lower()}"><span aria-hidden="true">{VERDICT_ICONS[level]}'
        f"</span> {escape(level)}</td>"
    )
    result = game.result
    outcome = result.get("outcome", "")
    if outcome.startswith(NOT_STARTED):
        return f'<tr>{name}{verdict_cell}<td colspan="5">{escape(outcome)}</td></tr>'
    reached = result.get("reached_gameplay_after_s")
    fps = result.get("fps") or {}
    cells = [
        clock_time(reached) if reached is not None else "not reached",
        f"{fps['average']:g}" if "average" in fps else "not recorded",
        f"{fps['low_1pct']:g}" if "low_1pct" in fps else "not recorded",
        str(len(game.of_type("issue"))),
        f"${result.get('spent_usd', 0):.3f}",
    ]
    return f"<tr>{name}{verdict_cell}{''.join(f'<td>{cell}</td>' for cell in cells)}</tr>"


def run_duration_s(run_folder: Path, games: list[GameReport]) -> float | None:
    """How long the run took, in seconds: from the first game's start_time to the last
    game's end_time; for runs from before end_time (S3.3.1), tester.log's first and
    last times; None if there's neither."""
    starts = [
        datetime.fromisoformat(game.of_type("meta")[0]["start_time"])
        for game in games
        if game.of_type("meta") and game.of_type("meta")[0].get("start_time")
    ]
    ends = [datetime.fromisoformat(g.result["end_time"]) for g in games if "end_time" in g.result]
    if starts and ends:
        return (max(ends) - min(starts)).total_seconds()
    return tester_log_duration_s(run_folder / TESTER_LOG_FILE)


def tester_log_duration_s(path: Path) -> float | None:
    """Seconds from the first to the last timed line of tester.log ("10:20:03 INFO ..."),
    or None without one. Its times have no date: a last time before the first is the next
    day (a run over 24 hours isn't expected)."""
    if not path.exists():
        return None
    seconds = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        found = TESTER_LOG_TIME.match(line)
        if found:
            hours, minutes, secs = (int(part) for part in found.groups())
            seconds.append(hours * 3600 + minutes * 60 + secs)
    if not seconds:
        return None
    elapsed = seconds[-1] - seconds[0]
    return elapsed + DAY_S if elapsed < 0 else elapsed


def game_section(number: int, game: GameReport) -> str:
    """One game's part of the page."""
    level = game.verdict.level
    video_id = f"video-{number}"
    video_html, has_video = video_part(game, video_id)
    error = game.result.get("error")
    error_html = f'<p class="error">Error: {escape(error)}</p>' if error else ""
    return f"""
<section aria-labelledby="game-{number}">
<h2 id="game-{number}">{escape(game.name)}
<span class="verdict verdict-{level.lower()}"><span aria-hidden="true">{VERDICT_ICONS[level]}</span>
{escape(level)}</span></h2>
<p class="reason">{escape(game.verdict.reason)}</p>
{facts_part(game)}
{error_html}
<h3>Video and the agent's steps</h3>
<div class="player">
{video_html}
{steps_part(game, video_id if has_video else None)}
</div>
<h3>Issues</h3>
{issues_part(game, video_id if has_video else None)}
<h3>Frame rate</h3>
{fps_part(game, video_id if has_video else None, number)}
</section>"""


def facts_list(facts: list[tuple[str, str]]) -> str:
    items = "".join(f"<div><dt>{escape(k)}</dt><dd>{escape(v)}</dd></div>" for k, v in facts)
    return f'<dl class="facts">{items}</dl>'


def facts_part(game: GameReport) -> str:
    result = game.result
    reached = result.get("reached_gameplay_after_s")
    played = result.get("played_s")
    calls = result.get("calls", 0)
    cost = f"${result.get('spent_usd', 0):.3f} ({calls} model call{'s' if calls != 1 else ''})"
    return facts_list(
        [
            ("Outcome", result.get("outcome", "run incomplete")),
            ("Time to gameplay", clock_time(reached) if reached is not None else "not reached"),
            ("Play time", clock_time(played) if played else "0:00"),
            ("Cost", cost),
        ]
    )


def video_part(game: GameReport, video_id: str) -> tuple[str, bool]:
    """The video element, or "Video not recorded" and why. Returns (html, has_video)."""
    result = game.result
    name = result.get("video")
    if name and (game.folder / name).exists():
        src = escape(f"{game.folder.name}/{name}")
        return f'<video src="{src}" id="{video_id}" controls preload="metadata"></video>', True
    if name:
        reason = f"{name} is missing"
    else:
        reason = result.get("video_not_recorded") or "no video in the run log"
    return f'<p class="missing">Video not recorded: {escape(reason)}</p>', False


def describe_action(action: dict) -> str:
    """ "press a", "hold b 1 s", "stick left up-left 1.5 s", "wait 1 s",
    "move left right 0.8 s + a held 0.5 s" (S1.10.3)."""
    if action.get("kind") == "move":
        text = (
            f"move {action.get('stick')} {action.get('direction', '').replace('_', '-')} "
            f"{action.get('duration_s', 0):g} s + {action.get('button')}"
        )
        hold = action.get("button_hold_s")
        return text + (f" held {hold:g} s" if hold else "")
    words = [action.get("kind", "?")]
    if action.get("button"):
        words.append(action["button"])
    if action.get("stick"):
        words += [action["stick"], action.get("direction", "").replace("_", "-")]
    if action.get("duration_s") is not None:
        words.append(f"{action['duration_s']:g} s")
    return " ".join(words)


def describe_step_actions(step: dict) -> str:
    """A step's action, then each action of its move plan (S1.10.3)."""
    actions = [step.get("action", {}), *step.get("then", [])]
    return ", then ".join(describe_action(action) for action in actions)


def steps_part(game: GameReport, video_id: str | None) -> str:
    """The agent's steps; with a video, each is a button that jumps the video to it."""
    steps = game.of_type("step")
    if not steps:
        return '<p class="missing">No agent steps in the run log.</p>'
    items = []
    for step in steps:
        at = step.get("at_s", 0)
        shot = step.get("screenshot_file")
        if shot:
            src = escape(f"{game.folder.name}/{shot}")
            picture = (
                f'<img src="{src}" alt="Screenshot at {clock_time(at)}" loading="lazy" width="160">'
            )
        else:
            problem = escape(step.get("problem") or "none")
            picture = f'<span class="step-missing">no screenshot: {problem}</span>'
        body = (
            f"{picture}"
            f'<span class="step-meta">{clock_time(at)} · {escape(step.get("screen_type", ""))} · '
            f"{escape(describe_step_actions(step))}</span>"
            f'<span class="step-reason">{escape(step.get("reason") or "")}</span>'
        )
        if step.get("dropped"):
            body += f'<span class="step-dropped">dropped: {escape(step["dropped"])}</span>'
        if video_id:
            items.append(
                f'<li><button type="button" class="step" data-video="{video_id}" '
                f'data-seek="{at:g}">{body}</button></li>'
            )
        else:
            items.append(f'<li><div class="step">{body}</div></li>')
    return f'<ol class="steps" aria-label="Agent steps">{"".join(items)}</ol>'


def issues_part(game: GameReport, video_id: str | None) -> str:
    """The issue list; with a video, each issue is a button that jumps the video to it."""
    issues = sorted(game.of_type("issue"), key=lambda issue: issue.get("at_s", 0))
    if not issues:
        return "<p>No issues found.</p>"
    items = []
    for issue in issues:
        label = escape(describe_issue(issue))
        if video_id:
            at = f"{issue.get('at_s', 0):g}"
            items.append(
                f'<li><button type="button" class="seek" data-video="{video_id}" '
                f'data-seek="{at}">{label}</button></li>'
            )
        else:
            items.append(f"<li>{label}</li>")
    return f'<ol class="issues">{"".join(items)}</ol>'


def fps_part(game: GameReport, video_id: str | None, number: int = 1) -> str:
    """FPS summary, chart and data table, or "FPS not recorded" and why. With a video,
    each second in the table is a button that jumps the video there, and so is a click
    on the chart (S3.4.3). number keeps the chart's ids apart from other games' (B11)."""
    result = game.result
    summary = result.get("fps")
    seconds = game.of_type("fps")
    if not summary and not seconds:
        reason = result.get("fps_not_recorded") or "no frame-time data in the run log"
        return f'<p class="missing">FPS not recorded: {escape(reason)}</p>'
    parts = []
    if summary:
        parts.append(
            facts_list(
                [
                    ("Average FPS", f"{summary.get('average', 0):g}"),
                    ("1% low", f"{summary.get('low_1pct', 0):g}"),
                    ("Stutters", f"{summary.get('stutters', 0)}"),
                ]
            )
        )
    if seconds:
        rows = "".join(
            f"<tr><td>{fps_time(line.get('at_s', 0), video_id)}</td>"
            f"<td>{line.get('fps', 0):g}</td></tr>"
            for line in seconds
        )
        parts.append(fps_chart(seconds, video_id, number))
        parts.append(
            "<details><summary>FPS per second (table)</summary><table>"
            '<thead><tr><th scope="col">Time</th><th scope="col">FPS</th></tr></thead>'
            f"<tbody>{rows}</tbody></table></details>"
        )
    return "\n".join(parts)


def fps_time(at_s: float, video_id: str | None) -> str:
    """A second in the FPS table: a button that jumps the video there, or just the time."""
    if not video_id:
        return clock_time(at_s)
    return (
        f'<button type="button" class="seek" data-video="{video_id}" '
        f'data-seek="{at_s:g}">{clock_time(at_s)}</button>'
    )


def fps_chart(seconds: list[dict], video_id: str | None, number: int) -> str:
    """An inline SVG line chart of FPS per second, with the FPS floor dashed. With a video,
    it carries what a click needs to jump the video (the script maps the click's x to a
    second through the plot's left edge and width)."""
    width, height, pad = 640, 180, 32
    top = max(FPS_FLOOR * 2, max(line.get("fps", 0) for line in seconds))
    last = max(line.get("at_s", 0) for line in seconds) or 1

    def x(at_s: float) -> float:
        return pad + (width - 2 * pad) * at_s / last

    def y(fps: float) -> float:
        return height - pad - (height - 2 * pad) * min(fps, top) / top

    points = " ".join(f"{x(ln.get('at_s', 0)):.1f},{y(ln.get('fps', 0)):.1f}" for ln in seconds)
    low = min(line.get("fps", 0) for line in seconds)
    description = (
        f"{len(seconds)} seconds measured; lowest {low:g} FPS; the dashed line is "
        f"{FPS_FLOOR} FPS. The table below has every value."
    )
    jump = ""
    if video_id:
        description += " Click the chart, or a time in the table, to jump the video there."
        jump = (
            f' data-video="{video_id}" data-last-s="{last:g}" data-plot-left="{pad}"'
            f' data-plot-width="{width - 2 * pad}"'
        )
    floor = f"{y(FPS_FLOOR):.1f}"
    title_id, desc_id = f"fps-title-{number}", f"fps-desc-{number}"
    return f"""<svg class="chart" role="img" viewBox="0 0 {width} {height}"{jump}
 aria-labelledby="{title_id} {desc_id}">
<title id="{title_id}">Frames per second over the session</title>
<desc id="{desc_id}">{escape(description)}</desc>
<line class="axis" x1="{pad}" y1="{height - pad}" x2="{width - pad}" y2="{height - pad}"/>
<line class="axis" x1="{pad}" y1="{pad}" x2="{pad}" y2="{height - pad}"/>
<line class="floor" x1="{pad}" y1="{floor}" x2="{width - pad}" y2="{floor}"/>
<text x="{width - pad}" y="{float(floor) - 4:.1f}" text-anchor="end">{FPS_FLOOR} FPS</text>
<text x="{pad - 4}" y="{pad + 4}" text-anchor="end">{top:g}</text>
<text x="{pad - 4}" y="{height - pad}" text-anchor="end">0</text>
<text x="{width - pad}" y="{height - 8}" text-anchor="end">{clock_time(last)}</text>
<polyline class="fps" points="{points}"/>
</svg>"""


def main(argv: list[str]) -> int:
    """Rebuild a run's report: python -m game_smoke_tester.report <run folder>."""
    parser = argparse.ArgumentParser(
        prog="python -m game_smoke_tester.report", description="Rebuild a run's report.html."
    )
    parser.add_argument("run_folder", type=Path, help="e.g. runs/20261124-150000")
    args = parser.parse_args(argv)
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter("%(message)s"))
    log.addHandler(console)
    log.setLevel(logging.INFO)
    try:
        if not args.run_folder.is_dir():
            log.error("No run folder at %s", args.run_folder)
            return 1
        build_report(args.run_folder)
        return 0
    finally:
        log.removeHandler(console)


STYLE = """
:root { color-scheme: light dark; --text: #1f2328; --muted: #59636e; --bg: #ffffff;
  --panel: #f6f8fa; --line: #d1d9e0; --focus: #0969da; --pass: #1a7f37; --warning: #9a6700;
  --fail: #cf222e; --inconclusive: #59636e; }
@media (prefers-color-scheme: dark) {
  :root { --text: #e6edf3; --muted: #9198a1; --bg: #0d1117; --panel: #151b23; --line: #3d444d;
    --focus: #4493f8; --pass: #3fb950; --warning: #d29922; --fail: #f85149;
    --inconclusive: #9198a1; }
}
* { box-sizing: border-box; }
body { margin: 0 auto; max-width: 72rem; padding: 1.5rem; font: 1rem/1.5 system-ui, sans-serif;
  color: var(--text); background: var(--bg); }
h1 { font-size: 1.6rem; margin: 0 0 .25rem; }
h2 { font-size: 1.35rem; margin: 2rem 0 .25rem; display: flex; gap: .75rem;
  align-items: baseline; flex-wrap: wrap; }
h3 { font-size: 1.05rem; margin: 1.5rem 0 .5rem; }
.summary, .reason { color: var(--muted); margin: 0; }
section { border-top: 1px solid var(--line); }
.verdict { font-size: 1rem; font-weight: 600; border: 2px solid currentColor;
  border-radius: 1rem; padding: 0 .6rem; }
.verdict-pass { color: var(--pass); } .verdict-warning { color: var(--warning); }
.verdict-fail { color: var(--fail); } .verdict-inconclusive { color: var(--inconclusive); }
.facts { display: flex; flex-wrap: wrap; gap: .5rem 2rem; margin: 1rem 0; }
.facts dt { color: var(--muted); font-size: .85rem; }
.facts dd { margin: 0; font-weight: 600; }
.error { color: var(--fail); font-weight: 600; }
.missing { color: var(--muted); font-style: italic; }
video { width: 100%; max-height: 60vh; background: #000; border-radius: .25rem; }
.issues { padding-left: 1.25rem; }
button { font: inherit; color: var(--text); background: var(--panel);
  border: 1px solid var(--line); border-radius: .25rem; padding: .25rem .6rem;
  min-height: 24px; cursor: pointer; }
button:hover { border-color: var(--focus); }
:focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }
.chart { width: 100%; max-width: 40rem; height: auto; }
.chart .axis { stroke: var(--muted); }
.chart .floor { stroke: var(--fail); stroke-dasharray: 6 4; }
.chart .fps { fill: none; stroke: var(--focus); stroke-width: 2; }
.chart text { fill: var(--muted); font-size: 12px; }
.chart[data-video] { cursor: pointer; }
.player { display: grid; grid-template-columns: minmax(0, 2fr) minmax(16rem, 1fr); gap: 1rem;
  align-items: start; }
@media (max-width: 50rem) { .player { grid-template-columns: 1fr; } }
.steps { list-style: none; margin: 0; padding: 0; max-height: 60vh; overflow: auto;
  position: relative; border: 1px solid var(--line); border-radius: .25rem; }
.step { display: grid; grid-template-columns: 5.5rem 1fr; gap: .15rem .6rem; width: 100%;
  text-align: left; border: 0; border-bottom: 1px solid var(--line); border-radius: 0;
  background: transparent; padding: .45rem; }
.step img, .step-missing { grid-row: span 2; width: 5.5rem; height: auto; }
.step-missing { font-size: .8rem; color: var(--muted); font-style: italic; }
.step-meta { font-size: .85rem; color: var(--muted); }
.step-dropped { grid-column: 2; font-size: .8rem; color: var(--warning); }
.step[aria-current="step"] { background: var(--panel); box-shadow: inset 4px 0 0 var(--focus); }
table { border-collapse: collapse; margin-top: .5rem; }
th, td { border: 1px solid var(--line); padding: .15rem .6rem; text-align: right; }
a { color: var(--focus); }
.table-scroll { overflow-x: auto; margin: 1rem 0; }
.results caption { text-align: left; font-weight: 600; padding-bottom: .25rem; }
.results thead th { background: var(--panel); }
.results th[scope="row"], .results td[class^="verdict-"], .results td[colspan] {
  text-align: left; }
.results td[class^="verdict-"] { font-weight: 600; }
.results tfoot { font-weight: 600; }
"""

SCRIPT = """
document.addEventListener("click", (event) => {
  const button = event.target.closest("[data-seek]");
  if (!button) return;
  const video = document.getElementById(button.dataset.video);
  if (!video) return;
  video.currentTime = parseFloat(button.dataset.seek);
  video.focus();
});

// A click on an FPS chart jumps its video to that second (S3.4.3): the click's x, in the
// chart's own coordinates, across the plot's width is the share of the session.
document.addEventListener("click", (event) => {
  const chart = event.target.closest("svg.chart[data-video]");
  if (!chart) return;
  const video = document.getElementById(chart.dataset.video);
  if (!video) return;
  const point = new DOMPoint(event.clientX, event.clientY)
    .matrixTransform(chart.getScreenCTM().inverse());
  const left = parseFloat(chart.dataset.plotLeft);
  const share = (point.x - left) / parseFloat(chart.dataset.plotWidth);
  video.currentTime = Math.min(Math.max(share, 0), 1) * parseFloat(chart.dataset.lastS);
  video.focus();
});

// Highlight the step the video has reached, and keep it in view in its list.
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
for (const video of document.querySelectorAll("video[id]")) {
  const steps = [...document.querySelectorAll(`.step[data-video="${video.id}"]`)];
  const times = steps.map((step) => parseFloat(step.dataset.seek));
  let current = null;
  video.addEventListener("timeupdate", () => {
    let low = 0, high = times.length - 1, found = -1;
    while (low <= high) {
      const middle = (low + high) >> 1;
      if (times[middle] <= video.currentTime) { found = middle; low = middle + 1; }
      else high = middle - 1;
    }
    const step = found >= 0 ? steps[found] : null;
    if (step === current) return;
    if (current) current.removeAttribute("aria-current");
    current = step;
    if (!step) return;
    step.setAttribute("aria-current", "step");
    const list = step.closest(".steps");
    const item = step.parentElement;
    list.scrollTo({ top: item.offsetTop - list.clientHeight / 3,
                    behavior: reduceMotion ? "auto" : "smooth" });
  });
}
"""

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>{style}</style>
</head>
<body>
<main>
<h1>{heading}</h1>
<p class="summary">{summary}</p>
{table}
{sections}
</main>
<script>{script}</script>
</body>
</html>
"""


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
