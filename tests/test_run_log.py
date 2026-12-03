"""Tests for game_smoke_tester.run_log: JSON lines (S1.4.5; fps S2.2.2; threads S2.1.1)."""

import json
from datetime import datetime

import pytest

from game_smoke_tester.controller import Action
from game_smoke_tester.run_log import RunLog

KEY = "AIza-test-key-not-real-123"


def lines(path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def write_session(log: RunLog) -> None:
    log.meta(game="Stand-in game", settings={"play_time_min": 3}, versions={"tester": "0.1.0"})
    log.step(
        at_s=1.25,
        screen_type="menu",
        action=Action(kind="press", button="a"),
        reason="Title screen",
        cost_usd=0.004,
        screenshot_file="step_0001.jpg",
        problem=None,
    )
    log.issue(at_s=5.0, kind="hang", detail={"duration_s": 6.5})
    log.result(outcome="played", calls=1, spent_usd=0.004, reached_gameplay_after_s=1.25)


# --- S1.4.5 AC1: meta line first, a line per step and issue, result line last ---


def test_session_is_logged_as_meta_steps_issues_then_result(tmp_path):
    """S1.4.5 AC1"""
    path = tmp_path / "run_log.jsonl"
    with RunLog(path) as log:
        write_session(log)

    meta, step, issue, result = lines(path)
    assert meta["type"] == "meta" and meta["game"] == "Stand-in game"
    assert meta["settings"] == {"play_time_min": 3} and meta["versions"] == {"tester": "0.1.0"}
    assert "T" in meta["start_time"]  # ISO 8601
    assert step == {
        "type": "step",
        "at_s": 1.25,
        "screen_type": "menu",
        "action": {"kind": "press", "button": "a"},
        "reason": "Title screen",
        "cost_usd": 0.004,
        "screenshot_file": "step_0001.jpg",
        "problem": None,
    }
    assert issue == {"type": "issue", "at_s": 5.0, "kind": "hang", "detail": {"duration_s": 6.5}}
    assert result == {
        "type": "result",
        "outcome": "played",
        "calls": 1,
        "spent_usd": 0.004,
        "reached_gameplay_after_s": 1.25,
        "end_time": result["end_time"],  # checked in the S3.3.1 test below
    }


def test_result_line_records_when_the_session_ended(tmp_path):
    """S3.3.1 AC1 (the run's duration needs each game's end time)"""
    path = tmp_path / "run_log.jsonl"
    with RunLog(path) as log:
        write_session(log)

    meta, *_, result = lines(path)
    end = datetime.fromisoformat(result["end_time"])
    assert end.tzinfo is not None  # local time with its offset, like start_time
    assert end >= datetime.fromisoformat(meta["start_time"])


def test_lines_before_the_meta_line_are_refused(tmp_path):
    """S1.4.5 AC1 (edge: the log always starts with the meta line)"""
    with RunLog(tmp_path / "run_log.jsonl") as log, pytest.raises(ValueError, match="meta"):
        log.step(1, "menu", Action(kind="press", button="a"), "x", 0.0, "s.jpg", None)


def test_a_thousand_steps_and_unicode_reasons_are_logged(tmp_path):
    """S1.4.5 AC1 (largest realistic input: a long run; non-ASCII text)"""
    path = tmp_path / "run_log.jsonl"
    with RunLog(path) as log:
        log.meta(game="Ōkami — 大神", settings={}, versions={})
        for n in range(1000):
            log.step(
                n,
                "gameplay",
                Action(kind="wait", duration_s=1),
                "→ keep going",
                0.0,
                f"step_{n:04}.jpg",
                None,
            )

    logged = lines(path)
    assert len(logged) == 1001
    assert logged[0]["game"] == "Ōkami — 大神" and logged[-1]["reason"] == "→ keep going"


# --- S1.4.5 AC2: every line written so far is complete if the run stops abruptly ---


def test_every_line_is_on_disk_as_soon_as_it_is_written(tmp_path):
    """S1.4.5 AC2 (read while the log is still open, as after a crash)"""
    path = tmp_path / "run_log.jsonl"
    log = RunLog(path).__enter__()
    try:
        log.meta(game="G", settings={}, versions={})
        log.step(1, "menu", Action(kind="press", button="a"), "x", 0.0, "step_0001.jpg", None)

        assert [line["type"] for line in lines(path)] == ["meta", "step"]
    finally:
        log.__exit__(None, None, None)


# --- S1.4.5 AC3: no line contains the API key ---


def test_no_line_contains_the_api_key(tmp_path, monkeypatch):
    """S1.4.5 AC3 (the key turns up in a reason, a problem, settings and a result)"""
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    path = tmp_path / "run_log.jsonl"
    with RunLog(path) as log:
        log.meta(game="G", settings={"note": f"key={KEY}"}, versions={})
        log.step(
            1,
            "menu",
            Action(kind="press", button="a"),
            f"saw {KEY}",
            0.0,
            "s.jpg",
            f"401 for key {KEY}",
        )
        log.result(outcome="agent error", calls=1, spent_usd=0.0, error=f"bad key {KEY}")

    text = path.read_text(encoding="utf-8")
    assert KEY not in text
    assert text.count("[redacted]") == 4


def test_no_key_set_changes_nothing(tmp_path, monkeypatch):
    """S1.4.5 AC3 (edge: without a key nothing is redacted)"""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    path = tmp_path / "run_log.jsonl"
    with RunLog(path) as log:
        log.meta(game="G", settings={}, versions={})

    assert "[redacted]" not in path.read_text(encoding="utf-8")


# --- S2.2.2: one fps line per second, in the format the report reads (docs/design/F3.2.md) ---


def test_fps_line_is_written_in_the_report_format(tmp_path):
    """S2.2.2 AC1 (the fps line format)"""
    path = tmp_path / "run_log.jsonl"
    with RunLog(path) as log:
        log.meta(game="Stand-in game", settings={}, versions={})
        log.fps(at_s=12.0, fps=58, worst_frame_ms=22.1)
        log.fps(at_s=13.0, fps=0, worst_frame_ms=None)

    assert lines(path)[1:] == [
        {"type": "fps", "at_s": 12.0, "fps": 58, "worst_frame_ms": 22.1},
        {"type": "fps", "at_s": 13.0, "fps": 0, "worst_frame_ms": None},
    ]


# --- S2.1.1: the watchdog thread writes issues while the agent writes steps ---


def test_lines_written_from_two_threads_never_interleave(tmp_path):
    """S2.1.1 AC1 (the crash issue is written from the watchdog's thread)"""
    import threading

    path = tmp_path / "run_log.jsonl"
    reason = "x" * 20_000  # long lines make a torn write likely without a lock
    with RunLog(path) as log:
        log.meta(game="Stand-in game", settings={}, versions={})

        def write_steps():
            for _ in range(200):
                log.step(
                    1.0, "menu", Action(kind="wait", duration_s=0.5), reason, 0.0, "s.jpg", None
                )

        def write_issues():
            for _ in range(200):
                log.issue(at_s=2.0, kind="crash", detail={"exit_code": 3, "note": reason})

        threads = [threading.Thread(target=write_steps), threading.Thread(target=write_issues)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

    written = lines(path)  # every line parses as JSON
    assert len(written) == 401
    assert sum(line["type"] == "issue" for line in written) == 200


# --- S1.4.6: a step's note goes in its line, only when there is one ---


def test_a_step_line_carries_its_note_only_when_it_has_one(tmp_path):
    """S1.4.6 AC2 (the notes are in the run log, for the AC3 check)"""
    path = tmp_path / "run_log.jsonl"
    wait = Action(kind="wait", duration_s=0.5)
    with RunLog(path) as log:
        log.meta(game="Stand-in game", settings={}, versions={})
        log.step(1.0, "gameplay", wait, "look around", 0.001, "s1.jpg", None, note="Y = inspect")
        log.step(2.0, "gameplay", wait, "keep going", 0.001, "s2.jpg", None)

    first, second = lines(path)[1:]
    assert first["note"] == "Y = inspect"
    assert "note" not in second


# --- S1.7.4 AC5: a step sent with the stuck notice says so ---


def test_a_step_sent_with_the_stuck_notice_has_stuck_true(tmp_path):
    """S1.7.4 AC5 (and S1.7.3 AC5: the target, written only when given)"""
    path = tmp_path / "run_log.jsonl"
    with RunLog(path) as log:
        log.meta(game="G", settings={}, versions={})
        for stuck, target in ((True, "the ledge"), (False, None)):
            log.step(1.0, "gameplay", Action(kind="press", button="a"), "r", 0.0, "s.jpg", None,
                     target=target, stuck=stuck)  # fmt: skip

    steps = lines(path)[1:]
    assert steps[0]["stuck"] is True and steps[0]["target"] == "the ledge"
    assert "stuck" not in steps[1] and "target" not in steps[1]


def test_a_step_notes_the_timeout_it_retried_only_when_there_was_one(tmp_path):
    """S1.9.1 AC1 (the run log says a step asked the model again, and why)"""
    path = tmp_path / "run_log.jsonl"
    with RunLog(path) as log:
        log.meta(game="G", settings={}, versions={})
        log.step(1.0, "menu", Action(kind="press", button="a"), "x", 0.004, "s1.jpg", None)
        log.step(
            2.0, "menu", Action(kind="press", button="a"), "x", 0.004, "s2.jpg", None,
            retried="504 DEADLINE_EXCEEDED",
        )  # fmt: skip

    _, plain, retried = lines(path)
    assert "retried" not in plain
    assert retried["retried"] == "504 DEADLINE_EXCEEDED"


# --- S1.10.3 AC1: a step with a plan logs each of its actions ---


def test_a_step_with_a_plan_logs_its_then_actions_and_what_was_dropped(tmp_path):
    """S1.10.3 AC1 (and "then" and "dropped" only when there are any: AC3)"""
    jump = Action(
        kind="move", stick="left", direction="right", duration_s=0.8, button="a", button_hold_s=0.5
    )
    path = tmp_path / "run_log.jsonl"
    with RunLog(path) as log:
        log.meta(game="G", settings={}, versions={})
        log.step(1.0, "gameplay", Action(kind="press", button="a"), "x", 0.004, "s1.jpg", None)
        log.step(
            2.0, "gameplay", jump, "ledge", 0.004, "s2.jpg", None,
            then=(Action(kind="press", button="x"),), dropped="then[1]: unknown button 'z'",
        )  # fmt: skip

    _, plain, planned = lines(path)
    assert "then" not in plain and "dropped" not in plain
    assert planned["action"] == {
        "kind": "move", "stick": "left", "direction": "right",
        "duration_s": 0.8, "button": "a", "button_hold_s": 0.5,
    }  # fmt: skip
    assert planned["then"] == [{"kind": "press", "button": "x"}]
    assert planned["dropped"] == "then[1]: unknown button 'z'"


# --- S5.3.2: the call line and the step's reply ---


def test_a_call_line_says_when_a_model_call_started(tmp_path):
    """S5.3.2 AC1: the page shows "asking the model" from this line until the step's."""
    path = tmp_path / "run_log.jsonl"
    with RunLog(path) as log:
        log.meta(game="Stand-in game", settings={}, versions={})
        log.call(at_s=64.2)
    assert lines(path)[1] == {"type": "call", "at_s": 64.2}


def test_a_steps_reply_is_written_only_when_there_is_one(tmp_path):
    """S5.3.2 AC1: the reply as received; none after a failed call."""
    path = tmp_path / "run_log.jsonl"
    step = {
        "at_s": 1.0,
        "screen_type": "menu",
        "action": Action(kind="press", button="a"),
        "reason": "Title screen",
        "cost_usd": 0.004,
        "screenshot_file": "step_0001.jpg",
        "problem": None,
    }
    with RunLog(path) as log:
        log.meta(game="Stand-in game", settings={}, versions={})
        log.step(**step, reply='{"screen_type": "menu"}')
        log.step(**step)
    with_reply, without = lines(path)[1:]
    assert with_reply["reply"] == '{"screen_type": "menu"}'
    assert "reply" not in without


def test_the_api_key_in_a_reply_is_redacted(tmp_path, monkeypatch):
    """S5.3.2 AC3: the API key never appears, whatever the model sends back."""
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    path = tmp_path / "run_log.jsonl"
    with RunLog(path) as log:
        log.meta(game="Stand-in game", settings={}, versions={})
        log.step(
            at_s=1.0,
            screen_type="menu",
            action=Action(kind="press", button="a"),
            reason="Title screen",
            cost_usd=0.004,
            screenshot_file="step_0001.jpg",
            problem=None,
            reply=f"<script>alert('{KEY}')</script>",
        )
    text = path.read_text(encoding="utf-8")
    assert KEY not in text
    assert lines(path)[1]["reply"] == "<script>alert('[redacted]')</script>"
