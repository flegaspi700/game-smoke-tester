"""Tests for the live feed: /api/run/live?after=N and panel_data.live_feed(), which turn a
run's new run-log lines into entries the page shows as they are.

The integration tests start the panel with tests/record_run.py as its run
command, then write run-log lines into the run's game folder the way a run
does. Built for S5.3.1 (steps and issues) and S5.3.2 (model calls).
"""

import json
import os
import time
from pathlib import Path

import pytest

from game_smoke_tester import panel_data
from tests.panel_helpers import get, get_json, post, running_panel, write_games

KEY = "AIza-test-key-not-real-864"
META = {"type": "meta", "game": "Recorded", "settings": {}, "versions": {}}


def step(at_s: float, number: int, **extra) -> dict:
    line = {
        "type": "step",
        "at_s": at_s,
        "screen_type": "menu",
        "action": {"kind": "press", "button": "a"},
        "reason": "Continue is highlighted",
        "cost_usd": 0.0081,
        "screenshot_file": f"step_{number:04}.jpg",
        "problem": None,
    }
    line.update(extra)
    return line


def append(path: Path, *lines: dict | str) -> None:
    """Add lines to a run log as RunLog writes them; a str is written as it is."""
    with path.open("a", encoding="utf-8", newline="\n") as run_log:
        for line in lines:
            run_log.write(line if isinstance(line, str) else json.dumps(line) + "\n")


@pytest.fixture
def live(tmp_path):
    """A panel with a recorded run going: yields (base url, the game's run-log path)."""
    env = {**os.environ, "GEMINI_API_KEY": KEY}
    config = write_games(tmp_path, ["Game A"])
    with running_panel(config, tmp_path / "runs", run_module="tests.record_run", env=env) as (
        base,
        _,
    ):
        status, started = post(base + "/api/run", {"games": ["Game A"], "confirmed": True})
        assert status == 200, started
        game_folder = tmp_path / "runs" / started["folder"] / "1-recorded"
        yield base, game_folder / "run_log.jsonl"
        post(base + "/api/run/stop", {})


# --- S5.3.1: steps and issues ---


def test_a_logged_step_and_issue_show_with_everything_the_page_needs(live):
    """S5.3.1 AC1"""
    base, run_log = live
    (run_log.parent / "step_0001.jpg").write_bytes(b"\xff\xd8 a jpeg")
    append(
        run_log,
        META,
        step(12.4, 1),
        {"type": "issue", "at_s": 62.0, "kind": "stutter", "detail": {"count": 3}},
    )
    answer = get_json(base + "/api/run/live?after=0")
    folder = answer["folder"]
    game, shown_step, issue = answer["entries"]
    assert answer["state"] == "running"
    assert answer["game"] == "Recorded"
    assert game == {"kind": "game", "line": 0, "text": "Game 1: Recorded"}
    assert shown_step == {
        "kind": "step",
        "line": 1,
        "time": "0:12",
        "screen": "menu",
        "action": "press a",
        "reason": "Continue is highlighted",
        "cost": "$0.008",
        "screenshot": f"/runs/{folder}/1-recorded/step_0001.jpg",
        "problems": [],
        "reply": None,
    }
    assert issue == {"kind": "issue", "line": 2, "text": "stutter at 1:02 (3 frames)"}
    assert get(base + shown_step["screenshot"])[0] == 200


def test_a_refreshed_page_catches_up_and_a_poll_gets_only_whats_new(live):
    """S5.3.1 AC2: after=0 (a page loaded mid-run) gives every line so far; after=next
    gives only the lines written since."""
    base, run_log = live
    append(run_log, META, *[step(n * 4.0, n) for n in range(1, 6)])
    caught_up = get_json(base + "/api/run/live?after=0")
    append(run_log, step(24.0, 6), step(28.0, 7))
    since = get_json(f"{base}/api/run/live?after={caught_up['next']}")
    assert [e["line"] for e in caught_up["entries"]] == [0, 1, 2, 3, 4, 5]
    assert caught_up["next"] == 6
    assert [e["line"] for e in since["entries"]] == [6, 7]
    assert since["next"] == 8


def test_a_half_written_line_waits_for_the_next_poll(live):
    """S5.3.1 AC2 (edge): the run may be writing a line just as the panel reads it."""
    base, run_log = live
    whole = json.dumps(step(4.0, 1))
    append(run_log, META, whole[:30])
    first = get_json(base + "/api/run/live?after=0")
    append(run_log, whole[30:] + "\n")
    second = get_json(f"{base}/api/run/live?after={first['next']}")
    assert first["next"] == 1 and [e["kind"] for e in first["entries"]] == ["game"]
    assert [e["line"] for e in second["entries"]] == [1]


def test_500_steps_come_back_fast_with_only_the_latest_200(live):
    """S5.3.1 AC3: the page gets at most the latest 200 entries (it keeps no more), and
    is told how many earlier ones there were."""
    base, run_log = live
    append(run_log, META, *[step(n * 2.0, n, reply="x" * 2000) for n in range(1, 501)])
    get_json(base + "/api/run/live?after=0")  # warm up
    started = time.perf_counter()
    answer = get_json(base + "/api/run/live?after=0")
    elapsed_s = time.perf_counter() - started
    assert len(answer["entries"]) == panel_data.MAX_LIVE_ENTRIES == 200
    assert answer["entries"][-1]["line"] == 500
    assert answer["earlier"] == 301  # the game line and the first 300 steps
    assert answer["next"] == 501
    assert elapsed_s < 1.0, f"took {elapsed_s:.2f} s"


def test_the_page_never_puts_run_text_in_as_html():
    """S5.3.1, S5.3.2 AC3: the page sets text with textContent only."""
    page = (Path(panel_data.__file__).parent / "panel_page" / "index.html").read_text("utf-8")
    assert "innerHTML" not in page
    assert "outerHTML" not in page
    assert "insertAdjacentHTML" not in page
    assert "document.write" not in page


# --- live_feed() on its own (unit) ---


def test_several_games_are_read_in_order_with_their_results(tmp_path):
    """S5.3.1: line numbers run on across the run's games, in game order."""
    run = tmp_path / "20261203-120000"
    for number, name in [(1, "game-a"), (2, "game-b")]:
        (run / f"{number}-{name}").mkdir(parents=True)
    first = run / "1-game-a" / "run_log.jsonl"
    second = run / "2-game-b" / "run_log.jsonl"
    append(first, {**META, "game": "Game A"}, step(4.0, 1))
    append(first, {"type": "result", "outcome": "played", "calls": 1, "spent_usd": 0.0081})
    append(second, {**META, "game": "Game B"}, {"type": "note", "text": "Ended 1 process"})
    feed = panel_data.live_feed(run, after=0)
    assert [(e["kind"], e["line"]) for e in feed["entries"]] == [
        ("game", 0),
        ("step", 1),
        ("result", 2),
        ("game", 3),
        ("note", 4),
    ]
    assert feed["entries"][2]["text"] == "Game A: played ($0.008, 1 model call)"
    assert feed["game"] == "Game B"


def test_a_move_plan_and_a_dropped_part_are_described(tmp_path):
    """S5.3.1 AC1: the action as the report writes it, plan included."""
    run = tmp_path / "20261203-120000"
    (run / "1-game").mkdir(parents=True)
    plan = step(
        4.0,
        1,
        screen_type="gameplay",
        action={"kind": "hold", "button": "a", "duration_s": 0.7},
        then=[{"kind": "stick", "stick": "left", "direction": "left", "duration_s": 0.5}],
        dropped="refused start or back in the plan while playing",
    )
    append(run / "1-game" / "run_log.jsonl", META, plan)
    entry = panel_data.live_feed(run, after=0)["entries"][1]
    assert entry["action"] == "hold a 0.7 s, then stick left left 0.5 s"
    assert entry["problems"] == [
        "Left out of the plan: refused start or back in the plan while playing"
    ]


def test_a_run_folder_with_no_games_yet_has_an_empty_feed(tmp_path):
    """S5.3.1 (edge): the run has only just made its folder."""
    run = tmp_path / "20261203-120000"
    run.mkdir()
    assert panel_data.live_feed(run, after=0) == {
        "entries": [],
        "next": 0,
        "earlier": 0,
        "game": None,
        "calling_for_s": None,
    }


# --- S5.3.2: model calls ---


def test_a_call_in_progress_shows_with_a_timer_then_its_reply(live):
    """S5.3.2 AC1"""
    base, run_log = live
    append(run_log, META, step(4.0, 1, reply="{}"), {"type": "call", "at_s": 8.0})
    time.sleep(1.2)
    asking = get_json(base + "/api/run/live?after=0")
    append(run_log, step(8.0, 2, reply='{"screen_type": "menu"}'))
    answered = get_json(f"{base}/api/run/live?after={asking['next']}")
    assert 1.0 <= asking["calling_for_s"] < 5.0
    assert [e["kind"] for e in asking["entries"]] == ["game", "step"]  # the call isn't an entry
    assert answered["calling_for_s"] is None
    assert answered["entries"][0]["reply"] == '{"screen_type": "menu"}'


@pytest.mark.parametrize(
    ("extra", "shown"),
    [
        (
            {"retried": "timed out after 30 s"},
            "The model call timed out and was made again: timed out after 30 s",
        ),
        (
            {"problem": "model call failed: timed out after 30 s", "reason": ""},
            "model call failed: timed out after 30 s",
        ),
        (
            {"problem": "unusable reply: not JSON", "reply": "<b>oops</b>", "reason": ""},
            "unusable reply: not JSON",
        ),
    ],
)
def test_a_timeout_retry_or_unusable_reply_is_shown_as_such(tmp_path, extra, shown):
    """S5.3.2 AC2"""
    run = tmp_path / "20261203-120000"
    (run / "1-game").mkdir(parents=True)
    append(run / "1-game" / "run_log.jsonl", META, step(4.0, 1, **extra))
    entry = panel_data.live_feed(run, after=0)["entries"][1]
    assert shown in entry["problems"]
    assert entry["reply"] == extra.get("reply")


def test_reply_markup_is_passed_as_text_and_the_api_key_never_appears(tmp_path, monkeypatch):
    """S5.3.2 AC3: the feed hands the page the reply as plain text (the page sets it with
    textContent), and a key in an older or damaged log is still replaced."""
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    run = tmp_path / "20261203-120000"
    (run / "1-game").mkdir(parents=True)
    markup = f"<img src=x onerror=alert('{KEY}')>"
    append(run / "1-game" / "run_log.jsonl", META, step(4.0, 1, reply=markup, reason=KEY))
    feed = panel_data.live_feed(run, after=0)
    assert KEY not in json.dumps(feed)
    assert feed["entries"][1]["reply"] == "<img src=x onerror=alert('[redacted]')>"
    assert feed["entries"][1]["reason"] == "[redacted]"
    page = (Path(panel_data.__file__).parent / "panel_page" / "index.html").read_text("utf-8")
    assert ".textContent = entry.reply" in page
