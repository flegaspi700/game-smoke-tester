"""Test helper: a fake vgamepad pad that logs every call, and 'unplug' when freed.

Unit tests of game_smoke_tester.controller pass fake_factory(log) as the
Controller's make_gamepad, then check the log. Built for F1.3.
"""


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
