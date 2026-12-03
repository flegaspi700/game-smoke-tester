"""F5.2 acceptance test: with the stand-in game and the fake model, Start runs it and the
report link appears when it ends.

The panel runs as its own process (tests/fake_panel.py) and starts runs with
tests/fake_run.py: the real run command with the fake model. The stand-in
game, capture and virtual pad are real, so keep games closed while it runs.
Built for F5.2.
"""

import uuid

import pytest

from tests.panel_helpers import get, post, running_panel, wait_for_state
from tests.run_helpers import tagged_still_running, write_config
from tests.tagged import end_tagged

KEY = "AIza-test-key-not-real-789"


@pytest.fixture
def tag():
    value = uuid.uuid4().hex
    yield value
    end_tagged(value)


@pytest.mark.xfail(strict=True, reason="F5.2 is being built")
def test_start_runs_the_game_and_the_report_link_appears_when_it_ends(tmp_path, tag, monkeypatch):
    """F5.2 Done when"""
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    config = write_config(tmp_path, tag)
    runs = tmp_path / "runs"
    with running_panel(config, runs, run_module="tests.fake_run") as (base, _):
        status, started = post(
            base + "/api/run", {"games": ["Stand-in game"], "demo": False, "confirmed": True}
        )
        assert status == 200, started
        finished = wait_for_state(base, "finished", timeout_s=90)
        report_status, _, report = get(base + finished["report"])

    assert finished["folder"] == started["folder"]
    assert report_status == 200 and "Stand-in game" in report
    assert tagged_still_running(tag) == []
