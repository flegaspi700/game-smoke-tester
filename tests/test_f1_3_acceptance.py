"""F1.3 acceptance test: a scripted sequence is read back as Xbox controller input.

Turns F1.3's Done when line into one end-to-end check of the virtual
controller, reading the pad back through XInput (tests/xinput.py). Built for
F1.3.
"""

import pytest

from tests.xinput import Recorder, read_pad


@pytest.mark.xfail(reason="F1.3 in progress: passes once S1.3.2 is done", strict=True)
def test_scripted_sequence_is_read_back_and_the_pad_is_gone_afterwards():
    """F1.3 Done when: a scripted sequence (press A, hold B for 1 s, left stick up
    for 2 s) is read back by Windows as input from a virtual Xbox controller, and
    the controller is gone afterwards."""
    from game_smoke_tester.controller import Action, Controller

    with Controller() as pad:
        index = pad.xinput_index
        with Recorder(index) as recording:
            pad.perform(Action(kind="press", button="a"))
            pad.perform(Action(kind="hold", button="b", duration_s=1.0))
            pad.perform(Action(kind="stick", stick="left", direction="up", duration_s=2.0))

    assert recording.seconds_where(lambda s: s.buttons & Recorder.A) >= 0.05
    assert 0.8 <= recording.seconds_where(lambda s: s.buttons & Recorder.B) <= 1.3
    assert 1.8 <= recording.seconds_where(lambda s: s.left_y > 30000) <= 2.3
    assert read_pad(index) is None
