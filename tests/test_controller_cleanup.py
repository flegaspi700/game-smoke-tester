"""Tests for game_smoke_tester.controller: no stuck inputs, however it ends (S1.3.2).

Unit tests use the fake gamepad (tests/fake_gamepad.py) to check the order
(release, then unplug). Integration tests plug in a real virtual pad one at a
time, find its slot as the one that appears (by a marker: ViGEm's own answer is wrong
with two pads), and wait for it to be gone before the next test. Keep games closed
while they run. Built for S1.3.2.
"""

import pytest

from game_smoke_tester import controller as controller_module
from game_smoke_tester.controller import Action, Controller
from tests.fake_gamepad import FakeGamepad, fake_factory
from tests.xinput import (
    BUTTON_BITS,
    NEUTRAL,
    find_slot,
    read_pad,
    wait_until_gone,
)

# --- S1.3.2 AC1: an error mid-action releases everything and unplugs ---


def stuck_mid_hold(monkeypatch, error: BaseException, seen: dict, pad, slot: int | None = None):
    """Push the left stick up, then hold B; the hold's wait reads slot (if given) and raises."""

    def failing_sleep(seconds):
        seen["during"] = read_pad(slot) if slot is not None else None
        raise error

    pad._set_stick("left", 0.0, 1.0)  # a stick pushed (the agent never moves and presses at once)
    monkeypatch.setattr(controller_module, "sleep", failing_sleep)
    pad.perform(Action(kind="hold", button="b", duration_s=5))


def test_error_mid_action_releases_every_input(monkeypatch):
    """S1.3.2 AC1 (all inputs released; real pad, read back while still plugged in)"""
    seen = {}
    with Controller() as pad:
        index = find_slot(pad)
        with pytest.raises(RuntimeError, match="mid-action"):
            stuck_mid_hold(monkeypatch, RuntimeError("failed mid-action"), seen, pad, index)
        after = read_pad(index)

    assert seen["during"].buttons & BUTTON_BITS["b"] and seen["during"].left_y > 30000
    assert after == NEUTRAL
    assert wait_until_gone(index, timeout_s=2)


def test_error_mid_action_unplugs_the_pad(monkeypatch):
    """S1.3.2 AC1 (controller unplugged; within 2 s, NFR2)"""
    seen = {}
    with pytest.raises(RuntimeError, match="mid-action"), Controller() as pad:
        index = find_slot(pad)
        stuck_mid_hold(monkeypatch, RuntimeError("failed mid-action"), seen, pad, index)

    assert seen["during"].buttons & BUTTON_BITS["b"]
    assert wait_until_gone(index, timeout_s=2)


@pytest.mark.parametrize("error", [RuntimeError("failed mid-action"), KeyboardInterrupt()])
def test_inputs_are_released_before_unplugging_and_the_error_goes_on(monkeypatch, error):
    """S1.3.2 AC1 (order: release, then unplug; Ctrl+C takes the same path)"""
    log = []
    with pytest.raises(type(error)), Controller(make_gamepad=fake_factory(log)) as pad:
        stuck_mid_hold(monkeypatch, error, {}, pad)

    assert log[-1] == "unplug"
    assert log[-3:-1] == [("reset", ()), ("update", ())]


def test_pad_is_unplugged_even_if_releasing_fails():
    """S1.3.2 AC1 (worst case: the pad itself errors while releasing)"""

    class BrokenPad(FakeGamepad):
        def reset(self):
            raise OSError("pad gone wrong")

    log = []
    with (
        pytest.raises(OSError, match="gone wrong"),
        Controller(make_gamepad=lambda: BrokenPad(log)),
    ):
        pass

    assert log[-1] == "unplug"


def test_pad_is_gone_after_a_normal_exit():
    """S1.3.2 AC1 (no error: the pad is still unplugged at the end; within 2 s, NFR2)"""
    with Controller() as pad:
        index = find_slot(pad)
        pad.perform(Action(kind="press", button="a"))

    assert wait_until_gone(index, timeout_s=2)
