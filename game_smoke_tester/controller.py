"""The virtual Xbox controller: a small set of checked actions, and no stuck inputs.

The run command (F1.5) holds one Controller for the whole run (decisions
2026-11-24, controller lifetime), and the agent loop (F1.4) turns each model
reply into an Action and calls perform(). Under the hood it's a vgamepad
Xbox 360 pad on the ViGEmBus driver (decisions 2026-11-23). Design:
docs/design/F1.3.md.

Two rules keep inputs from sticking: an error during an action releases
everything before it goes on up, and leaving the Controller (however that
happens) releases everything and unplugs the pad. vgamepad unplugs a pad
when its object is freed, so the Controller holds the only reference and
drops it to unplug. It doesn't report which XInput slot the pad got: ViGEm's
answer is wrong when another controller is plugged in (decisions 2026-11-24),
and games read any slot.

Built for S1.3.1 and S1.3.2; the "move" kind (a stick and a button together) for S1.10.1
(docs/design/F1.10.md).
"""

import math
import sys
import time
from dataclasses import dataclass

BUTTONS = {
    "a",
    "b",
    "x",
    "y",
    "lb",
    "rb",
    "lt",
    "rt",
    "start",
    "back",
    "ls",
    "rs",
    "dpad_up",
    "dpad_down",
    "dpad_left",
    "dpad_right",
}  # no "guide": it opens Xbox Game Bar and can take the agent out of the game
TRIGGERS = {"lt", "rt"}
STICKS = {"left", "right"}
DIAGONAL = math.sqrt(0.5)  # both axes equal, still full tilt
DIRECTION_XY = {
    "up": (0.0, 1.0),
    "down": (0.0, -1.0),
    "left": (-1.0, 0.0),
    "right": (1.0, 0.0),
    "up_left": (-DIAGONAL, DIAGONAL),
    "up_right": (DIAGONAL, DIAGONAL),
    "down_left": (-DIAGONAL, -DIAGONAL),
    "down_right": (DIAGONAL, -DIAGONAL),
}
DIRECTIONS = set(DIRECTION_XY)
KIND_FIELDS = {
    "press": {"button"},
    "hold": {"button", "duration_s"},
    "stick": {"stick", "direction", "duration_s"},
    "wait": {"duration_s"},
    "move": {"stick", "direction", "duration_s", "button"},  # S1.10.1: both together
}
OPTIONAL_KIND_FIELDS = {"move": {"button_hold_s"}}  # allowed for that kind, not needed
OPTIONAL_FIELDS = ("button", "stick", "direction", "duration_s", "button_hold_s")
MAX_DURATION_S = 10
TAP_S = 0.15
PLUG_IN_TRIES = 3
PLUG_IN_RETRY_S = 1

# vgamepad's XUSB_BUTTON names, by our button names (triggers are axes, not buttons).
XUSB_NAMES = {
    "a": "XUSB_GAMEPAD_A",
    "b": "XUSB_GAMEPAD_B",
    "x": "XUSB_GAMEPAD_X",
    "y": "XUSB_GAMEPAD_Y",
    "lb": "XUSB_GAMEPAD_LEFT_SHOULDER",
    "rb": "XUSB_GAMEPAD_RIGHT_SHOULDER",
    "start": "XUSB_GAMEPAD_START",
    "back": "XUSB_GAMEPAD_BACK",
    "ls": "XUSB_GAMEPAD_LEFT_THUMB",
    "rs": "XUSB_GAMEPAD_RIGHT_THUMB",
    "dpad_up": "XUSB_GAMEPAD_DPAD_UP",
    "dpad_down": "XUSB_GAMEPAD_DPAD_DOWN",
    "dpad_left": "XUSB_GAMEPAD_DPAD_LEFT",
    "dpad_right": "XUSB_GAMEPAD_DPAD_RIGHT",
}


class ActionError(ValueError):
    """The action can't be performed. The message says why."""


class ControllerError(Exception):
    """The virtual controller couldn't be plugged in. The message says why."""


@dataclass(frozen=True)
class Action:
    """One thing the agent asks the controller to do. Each kind uses only its own fields."""

    kind: str  # "press", "hold", "stick" or "wait"
    button: str | None = None  # press, hold
    stick: str | None = None  # stick
    direction: str | None = None  # stick
    duration_s: float | None = None  # hold, stick, wait, move: above 0, at most MAX_DURATION_S
    button_hold_s: float | None = None  # move only: hold the button this long (else a tap)


def check_action(action: Action) -> None:
    """Raise ActionError if action can't be performed: unknown names, wrong fields, bad duration."""
    needed = KIND_FIELDS.get(action.kind)
    if needed is None:
        raise ActionError(f"unknown kind {action.kind!r} (use one of {sorted(KIND_FIELDS)})")
    allowed = needed | OPTIONAL_KIND_FIELDS.get(action.kind, set())
    for field in OPTIONAL_FIELDS:
        present = getattr(action, field) is not None
        if field in needed and not present:
            raise ActionError(f"{action.kind} needs {field}")
        if field not in allowed and present:
            raise ActionError(f"{action.kind} doesn't take {field}")

    if "button" in needed and action.button not in BUTTONS:
        raise ActionError(f"unknown button {action.button!r} (use one of {sorted(BUTTONS)})")
    if "stick" in needed and action.stick not in STICKS:
        raise ActionError(f"unknown stick {action.stick!r} (use left or right)")
    if "direction" in needed and action.direction not in DIRECTIONS:
        raise ActionError(
            f"unknown direction {action.direction!r} (use one of {sorted(DIRECTIONS)})"
        )
    if "duration_s" in needed:
        duration = action.duration_s
        # bool is a subclass of int in Python, so rule it out first.
        is_number = isinstance(duration, int | float) and not isinstance(duration, bool)
        if not is_number or not math.isfinite(duration) or not 0 < duration <= MAX_DURATION_S:
            raise ActionError(
                f"duration_s must be above 0 and at most {MAX_DURATION_S} (got {duration!r})"
            )
    hold = action.button_hold_s
    if hold is not None:
        is_number = isinstance(hold, int | float) and not isinstance(hold, bool)
        if not is_number or not math.isfinite(hold) or not 0 < hold <= action.duration_s:
            raise ActionError(
                f"button_hold_s must be above 0 and at most the move's duration_s "
                f"({action.duration_s!r}) (got {hold!r})"
            )


def make_vgamepad():
    """Plug in a real virtual Xbox 360 pad.

    vgamepad connects to the ViGEmBus driver when it's imported, so it's
    imported here: a missing driver then fails this call, not the import of
    this module.
    """
    import vgamepad

    return vgamepad.VX360Gamepad()


class Controller:
    """A virtual Xbox controller, plugged in while the with block runs.

    make_gamepad makes the pad (a vgamepad.VX360Gamepad by default); tests
    pass a fake one.
    """

    def __init__(self, make_gamepad=make_vgamepad):
        self._make_gamepad = make_gamepad
        self._pad = None

    def __enter__(self) -> Controller:
        """Plug the pad in, trying up to PLUG_IN_TRIES times.

        The first plug-in on a PC can fail while Windows sets up its Xbox 360
        driver (S1.1.1). Raises ControllerError with the last reason.
        """
        for attempt in range(1, PLUG_IN_TRIES + 1):
            try:
                self._pad = self._make_gamepad()
                return self
            except Exception as error:  # vgamepad raises RuntimeError, or the import can fail
                last_error = error
                if attempt < PLUG_IN_TRIES:
                    time.sleep(PLUG_IN_RETRY_S)
        hint = " Is the ViGEmBus driver installed?" if "BUS_NOT_FOUND" in str(last_error) else ""
        raise ControllerError(
            f"couldn't plug in the virtual controller after {PLUG_IN_TRIES} tries: "
            f"{last_error}.{hint}"
        )

    def __exit__(self, *exc) -> None:
        """Release every input and unplug the pad. Never hides an error from the with block."""
        self.unplug()

    def unplug(self) -> None:
        """Release every input, then unplug by freeing the only reference to the pad."""
        if self._pad is None:
            return
        try:
            self.release_all()
        finally:
            self._pad = None  # vgamepad removes the pad when the object is freed

    def release_all(self) -> None:
        """All buttons up, triggers at 0, sticks centred."""
        self._pad.reset()
        self._pad.update()

    def perform(self, action: Action) -> None:
        """Check action, then carry it out; returns when it's over.

        A press is a TAP_S tap; a hold or stick push lasts its duration_s. A
        move pushes the stick for duration_s and, at the same moment, taps the
        button, or holds it for button_hold_s (S1.10.1).
        Raises ActionError before touching the pad if the action is bad. Any
        error during the action releases every input before it goes on up.
        """
        check_action(action)
        try:
            if action.kind == "press":
                self._set_button(action.button, pressed=True)
                sleep(TAP_S)
            elif action.kind == "hold":
                self._set_button(action.button, pressed=True)
                sleep(action.duration_s)
            elif action.kind == "stick":
                self._set_stick(action.stick, *DIRECTION_XY[action.direction])
                sleep(action.duration_s)
            elif action.kind == "move":
                self._set_stick(action.stick, *DIRECTION_XY[action.direction])
                self._set_button(action.button, pressed=True)
                held_s = min(action.button_hold_s or TAP_S, action.duration_s)
                sleep(held_s)
                self._set_button(action.button, pressed=False)
                sleep(action.duration_s - held_s)
            else:  # wait
                sleep(action.duration_s)
        finally:
            self.release_all()

    def _set_button(self, button: str, pressed: bool) -> None:
        if button in TRIGGERS:
            value = 1.0 if pressed else 0.0
            if button == "lt":
                self._pad.left_trigger_float(value_float=value)
            else:
                self._pad.right_trigger_float(value_float=value)
        else:
            import vgamepad

            xusb = getattr(vgamepad.XUSB_BUTTON, XUSB_NAMES[button])
            if pressed:
                self._pad.press_button(button=xusb)
            else:
                self._pad.release_button(button=xusb)
        self._pad.update()

    def _set_stick(self, stick: str, x: float, y: float) -> None:
        if stick == "left":
            self._pad.left_joystick_float(x_value_float=x, y_value_float=y)
        else:
            self._pad.right_joystick_float(x_value_float=x, y_value_float=y)
        self._pad.update()


def sleep(seconds: float) -> None:
    """time.sleep, as a module function so tests can make an action fail partway."""
    time.sleep(seconds)


def demo() -> int:
    """Manual check (S1.3.2 AC2): tap A, then circle the left stick, until Ctrl+C.

    Usage: uv run python -m game_smoke_tester.controller demo
    """
    with Controller() as pad:
        print("Virtual controller plugged in. Ctrl+C to stop.")
        try:
            while True:
                pad.perform(Action(kind="press", button="a"))
                for direction in DIRECTION_XY:
                    pad.perform(
                        Action(kind="stick", stick="left", direction=direction, duration_s=0.3)
                    )
        except KeyboardInterrupt:
            print("Ctrl+C: releasing inputs and unplugging.")
    print(f"Unplugged at {time.strftime('%H:%M:%S')}. Check joy.cpl now.")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] != ["demo"]:
        print(demo.__doc__)
        sys.exit(2)
    sys.exit(demo())
