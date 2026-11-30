"""Tests for game_smoke_tester.controller: actions, checks, plug-in and cleanup.

S1.3.1 (actions and checks, plug-in). Unit tests use the fake gamepad
(tests/fake_gamepad.py). Integration tests plug in one real virtual pad and
read it back through XInput (tests/xinput.py): keep games closed while they
run. S1.3.2's tests are in test_controller_cleanup.py, so their pads never
overlap with this module's. Built for S1.3.1.
"""

import math
from typing import NamedTuple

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
from tests.fake_gamepad import fake_factory
from tests.xinput import (
    BUTTON_BITS,
    NEUTRAL,
    Recorder,
    find_slot,
    read_pad,
    wait_until_gone,
)


class Plugged(NamedTuple):
    """A real virtual pad and the XInput slot it landed in."""

    controller: Controller
    slot: int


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
    """One real virtual pad for the module's integration tests.

    Waits for it to unplug at the end: a pad still unplugging when the next one
    plugs in gets a new device number, and Windows' first-time setup of that
    device is slow (seen 2026-11-24), which made later tests flaky.
    """
    with Controller() as controller:
        slot = find_slot(controller)
        yield Plugged(controller, slot)
    wait_until_gone(slot)


def perform_recorded(pad, action):
    with Recorder(pad.slot) as recording:
        pad.controller.perform(action)
    return recording


@pytest.mark.parametrize("button", ["a", "y", "lb", "start", "rs", "dpad_down"])
def test_press_is_read_back_as_a_tap(pad, button):
    """S1.3.1 AC1 (press)"""
    recording = perform_recorded(pad, Action(kind="press", button=button))

    held = recording.seconds_where(lambda s: s.buttons & BUTTON_BITS[button])
    assert 0.08 <= held <= 0.35
    assert read_pad(pad.slot) == NEUTRAL


@pytest.mark.parametrize(("button", "field"), [("lt", "left_trigger"), ("rt", "right_trigger")])
def test_trigger_hold_is_read_back_as_a_full_pull(pad, button, field):
    """S1.3.1 AC1 (hold, triggers)"""
    action = Action(kind="hold", button=button, duration_s=0.5)
    recording = perform_recorded(pad, action)

    pulled = recording.seconds_where(lambda s: getattr(s, field) == 255)
    assert 0.4 <= pulled <= 0.75
    assert read_pad(pad.slot) == NEUTRAL


def test_hold_is_read_back_for_its_duration(pad):
    """S1.3.1 AC1 (hold)"""
    recording = perform_recorded(pad, Action(kind="hold", button="x", duration_s=0.5))

    held = recording.seconds_where(lambda s: s.buttons & BUTTON_BITS["x"])
    assert 0.4 <= held <= 0.75
    assert read_pad(pad.slot) == NEUTRAL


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
    assert read_pad(pad.slot) == NEUTRAL


def test_wait_presses_nothing_for_its_duration(pad):
    """S1.3.1 AC1 (wait)"""
    recording = perform_recorded(pad, Action(kind="wait", duration_s=0.3))

    states = [state for _, state in recording.samples]
    assert states and all(state == NEUTRAL for state in states)
    assert recording.samples[-1][0] - recording.samples[0][0] >= 0.25


# --- S1.10.1 AC1: a combined action (move) is checked: stick, direction, button, duration ---

MOVE = {"kind": "move", "stick": "left", "direction": "right", "duration_s": 0.8, "button": "a"}


@pytest.mark.parametrize(
    "action",
    [
        Action(**MOVE),
        Action(**{**MOVE, "button_hold_s": 0.5}),
        Action(**{**MOVE, "button_hold_s": 0.8}),  # held the whole move
        Action(**{**MOVE, "stick": "right", "direction": "up_left", "button": "rt"}),
        Action(**{**MOVE, "duration_s": 10, "button_hold_s": 10}),  # the limits
    ],
)
def test_good_move_passes_the_check(action):
    """S1.10.1 AC1"""
    check_action(action)


@pytest.mark.parametrize(
    ("fields", "reason"),
    [
        ({**MOVE, "button": None}, "needs button"),
        ({**MOVE, "stick": None}, "needs stick"),
        ({**MOVE, "direction": None}, "needs direction"),
        ({**MOVE, "duration_s": None}, "needs duration_s"),
        ({**MOVE, "button": "guide"}, "unknown button 'guide'"),
        ({**MOVE, "direction": "north"}, "unknown direction"),
        ({**MOVE, "duration_s": 11}, "duration_s"),
        ({**MOVE, "button_hold_s": 0}, "button_hold_s"),
        ({**MOVE, "button_hold_s": -0.5}, "button_hold_s"),
        ({**MOVE, "button_hold_s": 0.9}, "button_hold_s"),  # longer than the move
        ({**MOVE, "button_hold_s": math.nan}, "button_hold_s"),
        ({**MOVE, "button_hold_s": True}, "button_hold_s"),
        (
            {"kind": "hold", "button": "a", "duration_s": 1, "button_hold_s": 0.5},
            "doesn't take button_hold_s",
        ),
        ({"kind": "press", "button": "a", "button_hold_s": 0.5}, "doesn't take button_hold_s"),
    ],
)
def test_bad_move_is_rejected_with_the_reason(fields, reason):
    """S1.10.1 AC1 (missing, unknown or out of range; button_hold_s is move's only)"""
    with pytest.raises(ActionError, match=reason):
        check_action(Action(**{k: v for k, v in fields.items() if v is not None}))


def test_a_move_sets_the_stick_and_the_button_together_then_releases_all():
    """S1.10.1 AC2 (unit: the order of the pad calls; the real pad is read back below)"""
    log = []
    with Controller(make_gamepad=fake_factory(log)) as pad:
        log.clear()
        pad.perform(Action(**{**MOVE, "duration_s": 0.2}))

    names = [entry[0] if isinstance(entry, tuple) else entry for entry in log]
    stick_at, press_at = names.index("left_joystick_float"), names.index("press_button")
    assert names.index("release_button") > max(stick_at, press_at)
    assert "reset" in names[names.index("release_button") :]


# --- S1.10.1 AC2: on the real pad, a move's stick and button go down together, then all up ---


def test_move_is_read_back_with_the_stick_and_the_tapped_button_together(pad):
    """S1.10.1 AC2 (button tapped at the start of the move)"""
    action = Action(kind="move", stick="left", direction="right", duration_s=0.5, button="a")
    recording = perform_recorded(pad, action)

    both = recording.seconds_where(
        lambda s: points(s, "left", "right") and s.buttons & BUTTON_BITS["a"]
    )
    pushed = recording.seconds_where(lambda s: points(s, "left", "right"))
    assert 0.08 <= both <= 0.35  # the tap, while the stick is pushed
    assert 0.4 <= pushed <= 0.75
    assert read_pad(pad.slot) == NEUTRAL


def test_move_with_a_held_button_is_read_back_for_the_hold(pad):
    """S1.10.1 AC2 (button_hold_s: a higher jump, held part of the move)"""
    action = Action(
        kind="move", stick="left", direction="left", duration_s=0.6, button="a", button_hold_s=0.4
    )
    recording = perform_recorded(pad, action)

    both = recording.seconds_where(
        lambda s: points(s, "left", "left") and s.buttons & BUTTON_BITS["a"]
    )
    assert 0.3 <= both <= 0.6
    assert recording.seconds_where(lambda s: points(s, "left", "left")) >= 0.5
    assert read_pad(pad.slot) == NEUTRAL
