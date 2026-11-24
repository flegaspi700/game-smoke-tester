"""Unit tests for game_smoke_tester.report.verdict(): one verdict per game (S3.2.1)."""

import pytest

from game_smoke_tester.report import Verdict, verdict

META = {"type": "meta", "game": "G", "settings": {}, "versions": {}, "start_time": "x"}


def step(at_s):
    return {"type": "step", "at_s": at_s, "screen_type": "gameplay", "action": {"kind": "wait"}}


def issue(kind, at_s=40.2, **detail):
    return {"type": "issue", "at_s": at_s, "kind": kind, "detail": detail}


def result(outcome="played", **fields):
    return {"type": "result", "outcome": outcome, "calls": 3, "spent_usd": 0.01, **fields}


# --- S3.2.1 AC1: a crash, hang or freeze is a Fail ---


@pytest.mark.parametrize(
    ("bad", "reason"),
    [
        (issue("crash", at_s=62.0, exit_code=3), "crash at 1:02"),
        (issue("hang", duration_s=6.5), "hang at 0:40 for 6.5 s"),
        (issue("freeze", duration_s=12), "freeze at 0:40 for 12 s"),
    ],
)
def test_crash_hang_or_freeze_is_a_fail(bad, reason):
    """S3.2.1 AC1"""
    assert verdict([META, step(1), bad, result()]) == Verdict("Fail", reason)


def test_a_fail_issue_wins_over_any_outcome_and_warnings():
    """S3.2.1 AC1 (edge: a crash that also stopped the game, plus warnings)"""
    lines = [META, issue("stutter", at_s=5), issue("crash", at_s=62.0), result("stopped: crash")]

    assert verdict(lines).level == "Fail"


def test_a_watchdog_stop_without_an_issue_line_is_still_a_fail():
    """S3.2.1 AC1 (edge: outcome "stopped: hang" but no issue line)"""
    assert verdict([META, result("stopped: hang")]) == Verdict("Fail", "stopped: hang")


# --- S3.2.1 AC2: only frame drops, stutters or black screens is a Warning ---


def test_only_warning_issues_is_a_warning_with_a_count():
    """S3.2.1 AC2"""
    lines = [
        META,
        issue("frame_drop", at_s=10),
        issue("stutter", at_s=20),
        issue("frame_drop", at_s=30),
        issue("black_screen", at_s=50),
        result(),
    ]

    assert verdict(lines) == Verdict("Warning", "2 frame drops, 1 stutter, 1 black screen")


# --- S3.2.1 AC3: not reached or stopped early, with no Fail issue: Inconclusive ---


@pytest.mark.parametrize(
    "outcome",
    [
        "didn't reach gameplay",
        "stopped: cost cap",
        "agent error",
        "stopped by user",
        "tester error",
        "didn't launch: no window from the game within 120 s",
    ],
)
def test_game_not_played_through_is_inconclusive_with_the_reason(outcome):
    """S3.2.1 AC3"""
    lines = [META, issue("stutter", at_s=5), result(outcome)]

    assert verdict(lines) == Verdict("Inconclusive", outcome)


# --- S3.2.1 AC4: played the full time with no issues: Pass ---


def test_played_through_with_no_issues_is_a_pass():
    """S3.2.1 AC4"""
    lines = [META, step(1), step(5), result(reached_gameplay_after_s=40, played_s=180)]

    assert verdict(lines) == Verdict("Pass", "played the full time with no issues")


def test_an_unknown_issue_kind_does_not_change_the_verdict():
    """S3.2.1 AC4 (edge: an issue kind the report doesn't know)"""
    assert verdict([META, issue("mystery"), result()]).level == "Pass"


# --- S3.2.1 AC5: an empty run log or one with no result line: Inconclusive ---


@pytest.mark.parametrize("lines", [[], [META], [META, step(1), issue("stutter")]])
def test_empty_or_unfinished_run_log_is_inconclusive_run_incomplete(lines):
    """S3.2.1 AC5"""
    assert verdict(lines) == Verdict("Inconclusive", "run incomplete")
