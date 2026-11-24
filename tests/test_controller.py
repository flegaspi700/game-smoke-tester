"""Tests for game_smoke_tester.controller: actions, checks, plug-in and cleanup.

Unit tests use FakeGamepad, which records every call (and being freed, which
is how a vgamepad pad unplugs). Integration tests plug in a real virtual pad
and read it back through XInput (tests/xinput.py): keep games closed while
they run. Built for S1.3.1 and S1.3.2.
"""

import math

import pytest

from game_smoke_tester import controller as controller_module
from game_smoke_tester.controller import (
    BUTTONS,
    DIRECTIONS,
    STICKS,
    Action,
    ActionError,
    Controller,
    ControllerError,
    check_action,
)
from tests.xinput import BUTTON_BITS, NEUTRAL, Recorder, read_pad


class FakeGamepad:
    """Stands in for vgamepad.VX360Gamepad: logs calls, and 'unplug' when freed."""

    def __init__(self, log: list):
        self.log = log
        log.append("plug_in")

    def __getattr__(self, name):
        def record(*args, **kwargs):
            self.log.append((name, kwargs or args))

        return record

    def __del__(self):
        self.log.append("unplug")


def fake_factory(log: list, failures: list[Exception] | None = None):
    """A make_gamepad that raises each of failures in turn, then makes FakeGamepads."""
    pending = list(failures or [])

    def make():
        if pending:
            raise pending.pop(0)
        return FakeGamepad(log)

    return make


@pytest.fixture
def no_retry_wait(monkeypatch):
    monkeypatch.setattr(controller_module, "PLUG_IN_RETRY_S", 0)


# --- S1.3.1 AC2: bad actions are rejected with the reason, nothing pressed ---


@pytest.mark.parametrize(
    ("action", "reason"),
    [
        (Action(kind="press", button="guide"), "unknown button 'guide'"),
        (Action(kind="press", button="z"), "unknown button 'z'"),
        (Action(kind="hold", button="", duration_s=1), "unknown button ''"),
        (Action(kind="stick", stick="left", direction="north", duration_s=1), "unknown direction"),
        (Action(kind="stick", stick="middle", direction="up", duration_s=1), "unknown stick"),
        (Action(kind="jump"), "unknown kind 'jump'"),
        (Action(kind="hold", button="a", duration_s=0), "duration_s"),
        (Action(kind="hold", button="a", duration_s=-1), "duration_s"),
        (Action(kind="wait", duration_s=10.01), "duration_s"),
        (Action(kind="wait", duration_s=math.nan), "duration_s"),
        (Action(kind="wait", duration_s=math.inf), "duration_s"),
        (Action(kind="wait", duration_s="2"), "duration_s"),
        (Action(kind="wait", duration_s=True), "duration_s"),
        (Action(kind="hold", button="a"), "needs duration_s"),
        (Action(kind="stick", stick="left", duration_s=1), "needs direction"),
        (Action(kind="press"), "needs button"),
        (Action(kind="press", button="a", duration_s=1), "doesn't take duration_s"),
        (Action(kind="wait", button="a", duration_s=1), "doesn't take button"),
    ],
)
def test_bad_action_is_rejected_with_the_reason(action, reason):
    """S1.3.1 AC2"""
    with pytest.raises(ActionError, match=reason):
        check_action(action)


@pytest.mark.parametrize(
    "action",
    [
        Action(kind="press", button="lt"),
        Action(kind="hold", button="dpad_left", duration_s=10),
        Action(kind="stick", stick="right", direction="down_left", duration_s=0.01),
        Action(kind="wait", duration_s=2),
    ],
)
def test_good_action_passes_the_check(action):
    """S1.3.1 AC2 (the limits themselves are allowed: up to 10 s)"""
    check_action(action)


def test_names_cover_the_pad_except_guide():
    """S1.3.1 AC2 (the names the model can use)"""
    assert "guide" not in BUTTONS
    assert len(BUTTONS) == 16
    assert sorted(STICKS) == ["left", "right"]
    assert len(DIRECTIONS) == 8


def test_rejected_action_presses_nothing():
    """S1.3.1 AC2 (nothing is pressed)"""
    log = []
    with Controller(make_gamepad=fake_factory(log)) as pad:
        before = list(log)
        with pytest.raises(ActionError):
            pad.perform(Action(kind="hold", button="guide", duration_s=1))
        assert log == before


# --- S1.3.1 AC3: a controller that can't be plugged in fails with the reason ---


def test_plug_in_is_retried_and_succeeds_on_the_third_try(no_retry_wait):
    """S1.3.1 AC3 (the first plug-in on a PC can fail, S1.1.1)"""
    log = []
    failures = [RuntimeError("Error: VIGEM_ERROR_TARGET_NOT_PLUGGED_IN")] * 2
    with Controller(make_gamepad=fake_factory(log, failures)):
        assert log == ["plug_in"]


def test_plug_in_failing_3_times_raises_with_the_reason(no_retry_wait):
    """S1.3.1 AC3 (plug-in fails 3 times)"""
    failures = [RuntimeError("Error: VIGEM_ERROR_TARGET_NOT_PLUGGED_IN")] * 3
    expected = "3 tries.*VIGEM_ERROR_TARGET_NOT_PLUGGED_IN"
    with (
        pytest.raises(ControllerError, match=expected),
        Controller(make_gamepad=fake_factory([], failures)),
    ):
        pass


def test_missing_driver_raises_naming_vigembus(no_retry_wait):
    """S1.3.1 AC3 (driver missing: vgamepad can't find the bus)"""
    failures = [RuntimeError("Error: VIGEM_ERROR_BUS_NOT_FOUND")] * 3
    expected = "VIGEM_ERROR_BUS_NOT_FOUND.*ViGEmBus"
    with (
        pytest.raises(ControllerError, match=expected),
        Controller(make_gamepad=fake_factory([], failures)),
    ):
        pass


# --- S1.3.1 AC1: each action is read back for as long as it lasts (real pad) ---


@pytest.fixture(scope="module")
def pad():
    """One real virtual pad for the module's integration tests."""
    with Controller() as controller:
        yield controller


def perform_recorded(pad, action):
    with Recorder(pad.xinput_index) as recording:
        pad.perform(action)
    return recording


@pytest.mark.parametrize("button", ["a", "y", "lb", "start", "rs", "dpad_down"])
def test_press_is_read_back_as_a_tap(pad, button):
    """S1.3.1 AC1 (press)"""
    recording = perform_recorded(pad, Action(kind="press", button=button))

    held = recording.seconds_where(lambda s: s.buttons & BUTTON_BITS[button])
    assert 0.08 <= held <= 0.35
    assert read_pad(pad.xinput_index) == NEUTRAL


@pytest.mark.parametrize(("button", "field"), [("lt", "left_trigger"), ("rt", "right_trigger")])
def test_trigger_hold_is_read_back_as_a_full_pull(pad, button, field):
    """S1.3.1 AC1 (hold, triggers)"""
    action = Action(kind="hold", button=button, duration_s=0.5)
    recording = perform_recorded(pad, action)

    pulled = recording.seconds_where(lambda s: getattr(s, field) == 255)
    assert 0.4 <= pulled <= 0.75
    assert read_pad(pad.xinput_index) == NEUTRAL


def test_hold_is_read_back_for_its_duration(pad):
    """S1.3.1 AC1 (hold)"""
    recording = perform_recorded(pad, Action(kind="hold", button="x", duration_s=0.5))

    held = recording.seconds_where(lambda s: s.buttons & BUTTON_BITS["x"])
    assert 0.4 <= held <= 0.75
    assert read_pad(pad.xinput_index) == NEUTRAL


SIGNS = {
    "up": (0, 1),
    "down": (0, -1),
    "left": (-1, 0),
    "right": (1, 0),
    "up_left": (-1, 1),
    "up_right": (1, 1),
    "down_left": (-1, -1),
    "down_right": (1, -1),
}


def points(state, stick: str, direction: str) -> bool:
    """True if stick is tilted well over in direction (diagonals at least 20000 per axis)."""
    x, y = (state.left_x, state.left_y) if stick == "left" else (state.right_x, state.right_y)
    sign_x, sign_y = SIGNS[direction]
    need = 20000 if sign_x and sign_y else 30000
    return all(
        (value * sign >= need) if sign else abs(value) < 2000
        for value, sign in ((x, sign_x), (y, sign_y))
    )


@pytest.mark.parametrize("stick", ["left", "right"])
@pytest.mark.parametrize("direction", sorted(SIGNS))
def test_stick_push_is_read_back_in_its_direction_for_its_duration(pad, stick, direction):
    """S1.3.1 AC1 (stick, all 8 directions on both sticks)"""
    action = Action(kind="stick", stick=stick, direction=direction, duration_s=0.3)
    recording = perform_recorded(pad, action)

    pushed = recording.seconds_where(lambda s: points(s, stick, direction))
    assert 0.22 <= pushed <= 0.5
    assert read_pad(pad.xinput_index) == NEUTRAL


def test_wait_presses_nothing_for_its_duration(pad):
    """S1.3.1 AC1 (wait)"""
    recording = perform_recorded(pad, Action(kind="wait", duration_s=0.3))

    states = [state for _, state in recording.samples]
    assert states and all(state == NEUTRAL for state in states)
    assert recording.samples[-1][0] - recording.samples[0][0] >= 0.25
