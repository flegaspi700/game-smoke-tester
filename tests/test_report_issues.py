"""Unit tests for the issue list's wording in game_smoke_tester.report (S3.4.2)."""

import re
from pathlib import Path

from game_smoke_tester.report import GameReport, Verdict, describe_issue, issues_part, steps_part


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


# --- S1.10.3 AC2-AC3: the steps panel shows a move and a plan's actions in order ---


def plan_game(step: dict) -> GameReport:
    return GameReport(Path("1-game"), [step], Verdict("Pass", "x"))


def test_the_steps_panel_shows_a_move_and_the_plans_actions_in_order():
    """S1.10.3 AC2"""
    step = {
        "type": "step", "at_s": 12.0, "screen_type": "gameplay", "reason": "jump to the ledge",
        "action": {"kind": "move", "stick": "left", "direction": "right", "duration_s": 0.8,
                   "button": "a", "button_hold_s": 0.5},
        "then": [{"kind": "press", "button": "x"},
                 {"kind": "stick", "stick": "left", "direction": "left", "duration_s": 0.5}],
        "screenshot_file": "step_0001.jpg",
    }  # fmt: skip

    html = steps_part(plan_game(step), None)

    text = " ".join(re.sub(r"<[^>]+>", " ", html).split())
    assert "move left right 0.8 s + a held 0.5 s, then press x, then stick left left 0.5 s" in text


def test_a_dropped_part_of_a_plan_is_shown():
    """S1.10.3 AC2 (what was dropped, so the report doesn't hide it)"""
    step = {
        "type": "step", "at_s": 1.0, "screen_type": "gameplay", "reason": "r",
        "action": {"kind": "press", "button": "a"}, "dropped": "then[0]: unknown button 'z'",
        "screenshot_file": "step_0001.jpg",
    }  # fmt: skip

    html = steps_part(plan_game(step), None)

    assert "dropped: then[0]: unknown button &#x27;z&#x27;" in html


def test_an_older_step_without_a_plan_reads_as_before():
    """S1.10.3 AC3"""
    step = {
        "type": "step", "at_s": 1.0, "screen_type": "menu", "reason": "r",
        "action": {"kind": "stick", "stick": "left", "direction": "up_left", "duration_s": 1.5},
        "screenshot_file": "step_0001.jpg",
    }  # fmt: skip

    html = steps_part(plan_game(step), None)

    assert "stick left up-left 1.5 s" in html and "then" not in html and "dropped" not in html
