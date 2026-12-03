"""End-to-end test of Stop from the panel: a real run of the stand-in game, with the
fake model, stopped mid-play from the panel (tests/fake_panel.py, tests/fake_run.py).
The virtual pad is real: keep games closed while it runs. Built for S5.2.1.
"""

import json
import time
import uuid

import pytest

from tests.panel_helpers import post, running_panel, wait_for_state
from tests.run_helpers import tagged_still_running, write_config
from tests.tagged import end_tagged
from tests.test_run import pads_back_to
from tests.xinput import connected_slots


@pytest.fixture
def tag():
    value = uuid.uuid4().hex
    yield value
    end_tagged(value)


def test_stop_mid_run_closes_the_game_unplugs_the_pad_and_builds_the_report(
    tmp_path, tag, monkeypatch
):
    """S5.2.1 AC3"""
    monkeypatch.setenv("GEMINI_API_KEY", "AIza-test-key-not-real-987")
    config = write_config(tmp_path, tag, play_time_min=2)  # still playing when stopped
    runs = tmp_path / "runs"
    before = connected_slots()
    with running_panel(config, runs, run_module="tests.fake_run") as (base, _):
        status, started = post(
            base + "/api/run", {"games": ["Stand-in game"], "demo": False, "confirmed": True}
        )
        assert status == 200, started
        game_log = runs / started["folder"] / "1-stand-in-game" / "run_log.jsonl"
        wait_for_steps(game_log, count=2, timeout_s=60)
        stop_status, _ = post(base + "/api/run/stop", {})
        finished = wait_for_state(base, "finished", timeout_s=60)

    lines = [json.loads(line) for line in game_log.read_text(encoding="utf-8").splitlines()]
    assert stop_status == 200
    assert lines[-1]["type"] == "result" and lines[-1]["outcome"] == "stopped by user"
    assert finished["report"] == f"/runs/{started['folder']}/report.html"
    assert (runs / started["folder"] / "report.html").exists()
    assert tagged_still_running(tag) == []
    assert pads_back_to(before)


def wait_for_steps(game_log, count: int, timeout_s: float) -> None:
    """Wait until the game's run log has count step lines (the agent is playing)."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if game_log.exists():
            text = game_log.read_text(encoding="utf-8")
            if text.count('"type": "step"') >= count:
                return
        time.sleep(0.25)
    raise AssertionError(f"no {count} steps within {timeout_s} s in {game_log}")
