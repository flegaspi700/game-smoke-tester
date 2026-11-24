"""Test helper: read an Xbox controller's state back through Windows' XInput.

The controller tests (test_controller.py, test_f1_3_acceptance.py) use it to
check what Windows, and so a game, actually sees from the virtual pad.
read_pad() takes one reading; Recorder samples on a background thread while
actions run. Built for F1.3.
"""

import ctypes
import threading
import time
from ctypes import wintypes
from dataclasses import dataclass

ERROR_DEVICE_NOT_CONNECTED = 1167
SAMPLE_EVERY_S = 0.02


class _Gamepad(ctypes.Structure):
    _fields_ = [
        ("wButtons", wintypes.WORD),
        ("bLeftTrigger", ctypes.c_ubyte),
        ("bRightTrigger", ctypes.c_ubyte),
        ("sThumbLX", ctypes.c_short),
        ("sThumbLY", ctypes.c_short),
        ("sThumbRX", ctypes.c_short),
        ("sThumbRY", ctypes.c_short),
    ]


class _State(ctypes.Structure):
    _fields_ = [("dwPacketNumber", wintypes.DWORD), ("Gamepad", _Gamepad)]


_xinput = ctypes.WinDLL("xinput1_4")


@dataclass(frozen=True)
class PadState:
    """One XInput reading. buttons is the XINPUT_GAMEPAD_* bit mask."""

    buttons: int
    left_trigger: int
    right_trigger: int
    left_x: int
    left_y: int
    right_x: int
    right_y: int

    def is_neutral(self) -> bool:
        return self == NEUTRAL


NEUTRAL = PadState(0, 0, 0, 0, 0, 0, 0)

# XINPUT_GAMEPAD_* button bits, by the controller module's button names.
BUTTON_BITS = {
    "dpad_up": 0x0001,
    "dpad_down": 0x0002,
    "dpad_left": 0x0004,
    "dpad_right": 0x0008,
    "start": 0x0010,
    "back": 0x0020,
    "ls": 0x0040,
    "rs": 0x0080,
    "lb": 0x0100,
    "rb": 0x0200,
    "a": 0x1000,
    "b": 0x2000,
    "x": 0x4000,
    "y": 0x8000,
}


def read_pad(index: int) -> PadState | None:
    """The state of XInput slot index (0-3), or None if no controller is there."""
    state = _State()
    if _xinput.XInputGetState(index, ctypes.byref(state)) == ERROR_DEVICE_NOT_CONNECTED:
        return None
    g = state.Gamepad
    return PadState(
        g.wButtons,
        g.bLeftTrigger,
        g.bRightTrigger,
        g.sThumbLX,
        g.sThumbLY,
        g.sThumbRX,
        g.sThumbRY,
    )


def connected_slots() -> set[int]:
    """The XInput slots (0-3) that have a controller in them now."""
    return {index for index in range(4) if read_pad(index) is not None}


def find_slot(controller, timeout_s: float = 2.0) -> int:
    """The XInput slot a plugged-in Controller's pad is in, found by a marker.

    Pulls both triggers fully, finds the slot that reads them, then releases
    and waits until that slot reads neutral. Done this way because ViGEm's
    own answer is wrong when another controller is plugged in, and other
    software on this PC (the Xbox app's GameInput services) can add XInput
    controllers of its own at any moment (decisions 2026-11-24).
    """
    deadline = time.monotonic() + timeout_s
    try:
        slot = marked_slot(controller, deadline)
    finally:
        controller.release_all()
    return wait_until_neutral(slot, deadline)


def marked_slot(controller, deadline: float) -> int:
    """The slot reading both triggers fully pulled.

    The marker is sent again on every poll: a report sent before Windows has
    finished setting up a just-plugged-in pad is lost (seen 2026-11-24).
    """
    while time.monotonic() < deadline:
        controller._set_button("lt", pressed=True)
        controller._set_button("rt", pressed=True)
        for slot in connected_slots():
            state = read_pad(slot)
            if state and state.left_trigger == 255 and state.right_trigger == 255:
                return slot
        time.sleep(0.02)
    raise AssertionError("the pad's marker (both triggers pulled) didn't show in any XInput slot")


def wait_until_neutral(slot: int, deadline: float) -> int:
    """Wait until slot reads neutral (the marker released); returns slot."""
    while read_pad(slot) != NEUTRAL:
        if time.monotonic() > deadline:
            raise AssertionError(f"XInput slot {slot} didn't return to neutral")
        time.sleep(0.02)
    return slot


def wait_until_gone(index: int, timeout_s: float = 3.0) -> bool:
    """Poll until slot index is empty. True if it emptied within timeout_s."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if read_pad(index) is None:
            return True
        time.sleep(0.05)
    return False


class Recorder:
    """Samples slot index every SAMPLE_EVERY_S on a thread, inside a with block."""

    A = BUTTON_BITS["a"]
    B = BUTTON_BITS["b"]

    def __init__(self, index: int):
        self.index = index
        self.samples: list[tuple[float, PadState | None]] = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def __enter__(self) -> Recorder:
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()
        self._thread.join()

    def _run(self) -> None:
        while not self._stop.is_set():
            self.samples.append((time.perf_counter(), read_pad(self.index)))
            time.sleep(SAMPLE_EVERY_S)

    def seconds_where(self, matches) -> float:
        """Total time the pad state matched, from consecutive samples' timestamps."""
        total = 0.0
        for (at, state), (next_at, _) in zip(self.samples, self.samples[1:], strict=False):
            if state is not None and matches(state):
                total += next_at - at
        return total
