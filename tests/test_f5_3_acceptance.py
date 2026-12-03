"""F5.3 acceptance test: during a stand-in run, each step shows on the page within 2 s of
being logged.

The panel runs as its own process and starts a real run of the stand-in game with
the fake model (tests/fake_panel.py, tests/fake_run.py). The test watches the
game's run log file closely, for when each step line is written, and polls
/api/run/live once a second as the page does, for when each step shows. Built for
F5.3.
"""

import time
import uuid

import pytest

from tests.panel_helpers import get_json, post, running_panel
from tests.run_helpers import write_config
from tests.tagged import end_tagged

POLL_EVERY_S = 1.0  # as the page (panel_page/index.html, POLL_EVERY_MS)
WATCH_EVERY_S = 0.05


@pytest.fixture
def tag():
    value = uuid.uuid4().hex
    yield value
    end_tagged(value)


@pytest.mark.xfail(strict=True, reason="F5.3 is being built")
def test_each_step_shows_on_the_page_within_2_s_of_being_logged(tmp_path, tag, monkeypatch):
    """F5.3 Done when"""
    monkeypatch.setenv("GEMINI_API_KEY", "AIza-test-key-not-real-135")
    runs = tmp_path / "runs"
    with running_panel(write_config(tmp_path, tag), runs, run_module="tests.fake_run") as (
        base,
        _,
    ):
        status, started = post(
            base + "/api/run", {"games": ["Stand-in game"], "demo": False, "confirmed": True}
        )
        assert status == 200, started
        game_log = runs / started["folder"] / "1-stand-in-game" / "run_log.jsonl"
        logged_at: dict[int, float] = {}  # a step's line number, when its line was written
        shown_at: dict[int, float] = {}  # ... when the live feed first gave it
        after, state, next_poll = 0, "running", 0.0
        deadline = time.monotonic() + 90
        while state == "running" and time.monotonic() < deadline:
            now = time.monotonic()
            if game_log.exists():
                text = game_log.read_text(encoding="utf-8")
                for number, line in enumerate(text.splitlines(keepends=True)):
                    if line.endswith("\n") and '"type": "step"' in line:
                        logged_at.setdefault(number, now)
            if now >= next_poll:
                live = get_json(f"{base}/api/run/live?after={after}")
                for entry in live["entries"]:
                    if entry["kind"] == "step":
                        shown_at.setdefault(entry["line"], time.monotonic())
                after, state, next_poll = live["next"], live["state"], now + POLL_EVERY_S
            time.sleep(WATCH_EVERY_S)

    assert state == "finished"
    assert len(logged_at) >= 3, "the stand-in run logged too few steps to judge"
    assert set(shown_at) == set(logged_at)
    late = {key: shown_at[key] - logged_at[key] for key in logged_at}
    assert max(late.values()) <= 2.0, late
