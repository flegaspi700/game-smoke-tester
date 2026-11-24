"""The run report: one self-contained report.html per run folder.

The run command (run.py) builds it at the end of every run, however it
ended; `uv run python -m game_smoke_tester.report runs/<time>` rebuilds it.
It reads each game's run log (run_log.py) and links the game's video
(recorder.py) and screenshots by relative path, so it works offline.
Decisions 2026-11-24 (report); design docs/design/F3.2.md, which also fixes
the run-log formats the watchdogs (F2.1) and frame times (F2.2) write.

Built for S3.2.1 (verdict), S3.2.2 and S3.2.3.
"""

from collections import Counter
from dataclasses import dataclass

FAIL_KINDS = ("crash", "hang", "freeze")
WARNING_KINDS = ("frame_drop", "stutter", "black_screen")
FAIL_OUTCOMES = ("stopped: crash", "stopped: hang")


@dataclass(frozen=True)
class Verdict:
    """One game's verdict: level is "Pass", "Warning", "Fail" or "Inconclusive"."""

    level: str
    reason: str


def verdict(lines: list[dict]) -> Verdict:
    """Work out a game's verdict from its run log lines, in this order:

    no result line: Inconclusive "run incomplete"; a crash, hang or freeze
    (or a watchdog stop): Fail; not played through: Inconclusive with the
    outcome; frame drops, stutters or black screens: Warning; else Pass.
    """
    results = [line for line in lines if line.get("type") == "result"]
    if not results:
        return Verdict("Inconclusive", "run incomplete")
    outcome = results[-1].get("outcome", "")
    issues = [line for line in lines if line.get("type") == "issue"]

    failures = [issue for issue in issues if issue.get("kind") in FAIL_KINDS]
    if failures:
        return Verdict("Fail", describe_issue(failures[0]))
    if outcome in FAIL_OUTCOMES:
        return Verdict("Fail", outcome)
    if outcome != "played":
        return Verdict("Inconclusive", outcome)

    warnings = Counter(issue["kind"] for issue in issues if issue.get("kind") in WARNING_KINDS)
    if warnings:
        counts = [count_of(warnings[kind], kind) for kind in WARNING_KINDS if warnings[kind]]
        return Verdict("Warning", ", ".join(counts))
    return Verdict("Pass", "played the full time with no issues")


def describe_issue(issue: dict) -> str:
    """ "hang at 0:40 for 6.5 s" from an issue line."""
    text = f"{issue['kind'].replace('_', ' ')} at {clock_time(issue.get('at_s', 0))}"
    duration = issue.get("detail", {}).get("duration_s")
    if duration is not None:
        text += f" for {duration:g} s"
    return text


def count_of(count: int, kind: str) -> str:
    """ "2 frame drops", "1 stutter"."""
    name = kind.replace("_", " ")
    return f"{count} {name}" + ("s" if count != 1 else "")


def clock_time(seconds: float) -> str:
    """ "1:02" from 62.0 seconds."""
    whole = int(seconds)
    return f"{whole // 60}:{whole % 60:02}"
