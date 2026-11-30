"""Unit tests for the issue list's wording in game_smoke_tester.report (S3.4.2)."""

from pathlib import Path

from game_smoke_tester.report import GameReport, Verdict, describe_issue, issues_part


def stutter(**detail) -> dict:
    return {"type": "issue", "at_s": 141.3, "kind": "stutter", "detail": detail}


def game_with(*issues: dict) -> GameReport:
    return GameReport(Path("1-game"), [*issues], Verdict("Warning", "x"))


# --- S3.4.2 AC1: a stutter covering several frames says how many ---


def test_a_stutter_of_three_frames_says_so():
    """S3.4.2 AC1"""
    assert describe_issue(stutter(count=3, worst_frame_ms=88.1)) == "stutter at 2:21 (3 frames)"


def test_the_issue_list_shows_the_stutter_count():
    """S3.4.2 AC1 (in the built list, with and without a video)"""
    game = game_with(stutter(count=3, worst_frame_ms=88.1))

    assert "stutter at 2:21 (3 frames)" in issues_part(game, "video-1")
    assert "stutter at 2:21 (3 frames)" in issues_part(game, None)


# --- S3.4.2 AC2: a single-frame stutter, or one from an older run log, has no count ---


def test_a_stutter_of_one_frame_has_no_count():
    """S3.4.2 AC2 (count 1)"""
    assert describe_issue(stutter(count=1, worst_frame_ms=61.0)) == "stutter at 2:21"


def test_a_stutter_from_an_older_run_log_has_no_count():
    """S3.4.2 AC2 (no count field)"""
    assert describe_issue(stutter()) == "stutter at 2:21"
    assert describe_issue({"type": "issue", "at_s": 141.3, "kind": "stutter"}) == "stutter at 2:21"


def test_a_count_on_another_kind_of_issue_is_not_shown():
    """S3.4.2 AC1 (edge: only stutters count frames)"""
    issue = {"type": "issue", "at_s": 10, "kind": "frame_drop", "detail": {"count": 4}}

    assert describe_issue(issue) == "frame drop at 0:10"
