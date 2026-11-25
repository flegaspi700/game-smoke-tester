"""Tests for the tests' own cleanup of tagged stand-in processes (tests/tagged.py).

B3: a fixture's cleanup stopped at the first tagged process that had exited
between being listed and being killed, and left the rest running.
"""

import contextlib
import subprocess
import sys
import uuid

import psutil
import pytest

from tests import tagged

SLEEP_60_S = "import time; time.sleep(60)"


@pytest.fixture
def tag():
    value = uuid.uuid4().hex
    yield value
    for process in tagged.tagged_processes(value):
        with contextlib.suppress(psutil.NoSuchProcess):
            process.kill()


def exited_process() -> psutil.Process:
    """A real process, looked up while it ran, that has since exited."""
    script = "import os, time; print(os.getpid(), flush=True); time.sleep(0.5)"
    popen = subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE, text=True)
    process = psutil.Process(int(popen.stdout.readline()))
    popen.communicate()
    del popen  # let go of every handle, so the process is really gone
    return process


def test_a_process_gone_before_it_is_killed_does_not_stop_the_rest_being_ended(tag, monkeypatch):
    """B3 (a helper process exits between the cleanup listing it and killing it)"""
    live = [subprocess.Popen([sys.executable, "-c", SLEEP_60_S, tag]) for _ in range(2)]
    gone = exited_process()
    listed = tagged.tagged_processes
    monkeypatch.setattr(tagged, "tagged_processes", lambda value: [gone, *listed(value)])

    tagged.end_tagged(tag)

    for popen in live:
        assert popen.wait(timeout=5) is not None
    assert listed(tag) == []
