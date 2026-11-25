"""Find and end a test's own stand-in processes by their tag.

Tests give each stand-in game a unique `--tag` (tests/stand_in_game.py ignores
it), so a test can check, and clean up, exactly the processes it caused. Used
by the `tag` fixtures in test_launcher.py and test_run.py. Built for B3.
"""

import contextlib

import psutil


def tagged_processes(tag: str) -> list[psutil.Process]:
    """Running processes whose command line includes tag."""
    return [p for p in psutil.process_iter(["cmdline"]) if tag in (p.info["cmdline"] or [])]


def end_tagged(tag: str, passes: int = 3, wait_s: float = 5) -> None:
    """End every process tagged with tag, and wait for them to go.

    A process can exit between being listed and being killed (a launcher or
    helper finishing); it's skipped rather than stopping the cleanup (B3).
    Each pass lists again, to catch a game a helper started after the list.
    """
    for _ in range(passes):
        found = [process for process in tagged_processes(tag) if process.is_running()]
        if not found:
            return
        for process in found:
            with contextlib.suppress(psutil.NoSuchProcess):
                process.kill()
        psutil.wait_procs(found, timeout=wait_s)
