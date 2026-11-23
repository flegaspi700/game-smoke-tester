"""Spike S1.1.1: does a virtual Xbox controller reach PC Game Pass games?

Throwaway code for the controller spike, not part of the product. It plugs
in a virtual Xbox 360 pad through ViGEmBus (via the vgamepad package),
either reads it back through XInput or presses a fixed menu sequence, and
always releases every input and unplugs the pad on exit, including Ctrl+C.

Usage (in a venv with vgamepad 0.2.0 installed with
VGAMEPAD_SKIP_VIGEMBUS_INSTALL=true, see docs/decisions.md):
    python spike_controller.py check   # plug in, read back through XInput, unplug
    python spike_controller.py menu    # countdown, then press a menu sequence
"""

import ctypes
import gc
import sys
import time
from ctypes import wintypes

import vgamepad as vg

ERROR_DEVICE_NOT_CONNECTED = 1167
COUNTDOWN_S = 10


class XInputGamepad(ctypes.Structure):
    _fields_ = [
        ("wButtons", wintypes.WORD),
        ("bLeftTrigger", ctypes.c_ubyte),
        ("bRightTrigger", ctypes.c_ubyte),
        ("sThumbLX", ctypes.c_short),
        ("sThumbLY", ctypes.c_short),
        ("sThumbRX", ctypes.c_short),
        ("sThumbRY", ctypes.c_short),
    ]


class XInputState(ctypes.Structure):
    _fields_ = [("dwPacketNumber", wintypes.DWORD), ("Gamepad", XInputGamepad)]


xinput = ctypes.WinDLL("xinput1_4")


def read_pad(index):
    """Return the XInput state of user index 0-3, or None if nothing is connected there."""
    state = XInputState()
    if xinput.XInputGetState(index, ctypes.byref(state)) == ERROR_DEVICE_NOT_CONNECTED:
        return None
    return state.Gamepad


def log(message):
    print(f"{time.strftime('%H:%M:%S')}  {message}", flush=True)


def tap(pad, button, hold_s=0.15):
    pad.press_button(button=button)
    pad.update()
    time.sleep(hold_s)
    pad.release_button(button=button)
    pad.update()


def stick(pad, x, y, hold_s):
    pad.left_joystick_float(x_value_float=x, y_value_float=y)
    pad.update()
    time.sleep(hold_s)
    pad.left_joystick_float(x_value_float=0.0, y_value_float=0.0)
    pad.update()


def check(pad):
    """Read the pad back through XInput: plugged in, A pressed, stick up, all released."""
    time.sleep(0.5)  # give Windows a moment to enumerate the new pad
    index = pad.get_index()
    results = {"pad visible to XInput": read_pad(index) is not None}

    pad.press_button(button=vg.XUSB_BUTTON.XUSB_GAMEPAD_A)
    pad.update()
    time.sleep(0.1)
    state = read_pad(index)
    results["A reads as pressed"] = bool(state and state.wButtons & 0x1000)

    pad.reset()
    pad.left_joystick_float(x_value_float=0.0, y_value_float=1.0)
    pad.update()
    time.sleep(0.1)
    state = read_pad(index)
    results["left stick reads as up"] = bool(state and state.sThumbLY > 30000)

    pad.reset()
    pad.update()
    time.sleep(0.1)
    state = read_pad(index)
    results["all inputs released"] = bool(state and state.wButtons == 0 and state.sThumbLY == 0)

    for name, ok in results.items():
        log(f"{'PASS' if ok else 'FAIL'}  {name} (XInput user index {index})")
    return index


def menu(pad):
    """Press a fixed sequence a title screen or main menu should visibly react to."""
    B = vg.XUSB_BUTTON
    log(f"Pad plugged in. Switch to the game now: starting in {COUNTDOWN_S} s.")
    time.sleep(COUNTDOWN_S)
    steps = [
        ("press A (title screen: 'press any button')", lambda: tap(pad, B.XUSB_GAMEPAD_A)),
        ("wait 3 s", lambda: time.sleep(3)),
        ("D-pad down", lambda: tap(pad, B.XUSB_GAMEPAD_DPAD_DOWN)),
        ("wait 1 s", lambda: time.sleep(1)),
        ("D-pad down", lambda: tap(pad, B.XUSB_GAMEPAD_DPAD_DOWN)),
        ("wait 1 s", lambda: time.sleep(1)),
        ("left stick up for 0.3 s", lambda: stick(pad, 0.0, 1.0, 0.3)),
        ("wait 1 s", lambda: time.sleep(1)),
        ("left stick down for 0.3 s", lambda: stick(pad, 0.0, -1.0, 0.3)),
        ("wait 1 s", lambda: time.sleep(1)),
        ("press B (back out, if a submenu opened)", lambda: tap(pad, B.XUSB_GAMEPAD_B)),
    ]
    for name, action in steps:
        log(name)
        action()
    log("Sequence done.")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("check", "menu"):
        print(__doc__)
        return 2
    pad = vg.VX360Gamepad()
    index = None
    try:
        index = pad.get_index()
        if mode == "check":
            check(pad)
        else:
            menu(pad)
    except KeyboardInterrupt:
        log("Ctrl+C: stopping.")
    finally:
        pad.reset()
        pad.update()
        del pad  # vgamepad unplugs the pad when the object is freed
        gc.collect()
        time.sleep(0.5)
        if index is not None:
            gone = read_pad(index) is None
            log(f"{'PASS' if gone else 'FAIL'}  pad unplugged (XInput index {index} {'empty' if gone else 'still connected'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
