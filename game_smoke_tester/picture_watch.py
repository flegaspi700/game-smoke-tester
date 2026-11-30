"""The picture watch: notice a frozen picture or a black screen while the agent plays.

The run command (run.py) wraps each game's session in a PictureWatch, next
to the crash and hang Watchdog (watchdog.py), on the session's
WindowCapture (capture.py). Its thread takes the latest picture twice a
second and hands it to a PictureChecker, with what the agent is doing
(agent.PlayState: playing or not, the last screen type, when it last sent
input). The checker writes nothing itself: it returns issues, which the
watch writes to the run log (run_log.py) when each problem ends, or when
the watch stops while one is still going. The run command stops it as the
session ends, before the result line (stop(); __exit__ stops it too).

- **Freeze** (S2.3.1): during play, the picture changes over under 0.1% of
  its pixels (capture.changed_share) for FREEZE_S or more, while the agent
  sent input since it stopped changing and the screen isn't a menu or a
  loading screen. A Fail kind in the report.
- **Black screen** (S2.3.2): during play, BLACK_SHARE or more of the pixels
  are near-black for BLACK_S or more. A Warning kind. A black picture isn't
  also counted as a freeze.

Decision 2026-11-30 (F2.3: a watchdog thread, not the agent's steps).
Built for S2.3.1 (freezes) and S2.3.2 (black screens); the 0.1% "still" for B13.
"""

import logging
import threading
import time

import numpy
from PIL import Image

from game_smoke_tester.agent import PlaySnapshot, PlayState
from game_smoke_tester.capture import CHANGE_SIZE, NoFrame, WindowCapture, changed_share
from game_smoke_tester.run_log import RunLog

SAMPLE_S = 0.5  # how often the picture is checked, as the hang watchdog's ping (F2.1)
FREEZE_S = 10  # S2.3.1 AC1, and the epic's default for freezes and black screens
# Under 0.1% of the pixels changing: S2.3.1 AC1 (changed for B13). At 1%, Hornet attacking in
# place in Silksong's still 2D scene (0.1-0.8% a step, measured on the exit run's video) was
# called a freeze; a picture that has really stopped changes 0%.
FREEZE_CHANGE_BELOW = 0.001
NOT_PLAYED_SCREENS = ("menu", "loading")  # S2.3.1 AC2: a still menu or loading screen is fine
BLACK_S = 10  # S2.3.2 AC1
BLACK_SHARE = 0.98  # S2.3.2 AC1: 98% or more of the pixels near-black
NEAR_BLACK = 16  # of 255 brightness; guessed, the same as changed_share's noise tolerance

Issue = tuple[float, str, dict]  # (session seconds, kind, detail), as frame_rate's issues

log = logging.getLogger(__name__)


def black_share(image: Image.Image) -> float:
    """The share of image's pixels that are near-black (0 to 1), measured on a shrunk grey
    copy, as changed_share() measures change."""
    grey = numpy.asarray(image.convert("L").resize(CHANGE_SIZE))
    return float((grey <= NEAR_BLACK).mean())


class PictureChecker:
    """Follows the pictures of one session and returns freezes and black screens as they end.

    sample() takes each picture (None if there's none) with its session time
    and the agent's PlaySnapshot; finish() ends the session. Times are session
    seconds, the same as the agent's (last_input_s too).
    """

    def __init__(self):
        self._reference: Image.Image | None = None  # the picture the still stretch began with
        self._still_since: float | None = None
        self._freeze = False  # the still stretch counts as a freeze
        self._black_since: float | None = None

    def sample(self, now_s: float, picture: Image.Image | None, state: PlaySnapshot) -> list[Issue]:
        """Check one picture taken at now_s; returns the problems it ended, if any."""
        if picture is None or not state.playing:
            return self.finish(now_s)
        black = black_share(picture) >= BLACK_SHARE
        issues = [] if black else self._end_black(now_s)
        if black and self._black_since is None:
            self._black_since = now_s

        if black or self._reference is None or self._changed(picture):
            issues += self._end_freeze(now_s)
            # A black picture starts no still stretch: it's a black screen, not a freeze.
            self._reference = None if black else picture
            self._still_since = None if black else now_s
        elif self._is_freeze(now_s, state):
            self._freeze = True
        return issues

    def finish(self, now_s: float) -> list[Issue]:
        """End both stretches at now_s (the session ended, play stopped, or no picture)."""
        issues = self._end_freeze(now_s) + self._end_black(now_s)
        self._reference = self._still_since = None
        return issues

    def _changed(self, picture: Image.Image) -> bool:
        return changed_share(self._reference, picture) >= FREEZE_CHANGE_BELOW

    def _is_freeze(self, now_s: float, state: PlaySnapshot) -> bool:
        """Still long enough, with input sent since the picture stopped changing, on a
        screen that should be moving."""
        return (
            now_s - self._still_since >= FREEZE_S
            and state.last_input_s is not None
            and state.last_input_s >= self._still_since
            and state.screen_type not in NOT_PLAYED_SCREENS
        )

    def _end_freeze(self, now_s: float) -> list[Issue]:
        if not self._freeze:
            return []
        self._freeze = False
        return [(self._still_since, "freeze", {"duration_s": round(now_s - self._still_since, 1)})]

    def _end_black(self, now_s: float) -> list[Issue]:
        since, self._black_since = self._black_since, None
        if since is None or now_s - since < BLACK_S:
            return []
        return [(since, "black_screen", {"duration_s": round(now_s - since, 1)})]


class PictureWatch:
    """Checks the game's picture from __enter__ until __exit__, on its own thread.

    started is the time.monotonic() value session time counts from (the
    video's start), so issue times line up with the run log and the video.
    """

    def __init__(
        self, capture: WindowCapture, run_log: RunLog, play_state: PlayState, started: float
    ):
        self.capture = capture
        self.run_log = run_log
        self.play_state = play_state
        self.started = started
        self.checker = PictureChecker()
        self._ending = threading.Event()
        self._thread: threading.Thread | None = None

    def __enter__(self) -> PictureWatch:
        self._thread = threading.Thread(target=self._watch, name="picture-watch", daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self.stop()

    def stop(self) -> None:
        """Stop watching; a problem still going is written with its duration so far.
        Only the first call does anything."""
        if self._ending.is_set():
            return
        self._ending.set()
        if self._thread is not None:
            self._thread.join()
        self._write(self.checker.finish(time.monotonic() - self.started))

    def _watch(self) -> None:
        while not self._ending.wait(SAMPLE_S):
            picture = self.capture.grab()
            now_s = time.monotonic() - self.started
            state = self.play_state.read()
            self._write(
                self.checker.sample(now_s, None if isinstance(picture, NoFrame) else picture, state)
            )

    def _write(self, issues: list[Issue]) -> None:
        for at_s, kind, detail in issues:
            self.run_log.issue(at_s, kind, detail)
            log.warning(
                "%s at %.1f s for %.1f s", kind.replace("_", " "), at_s, detail["duration_s"]
            )
