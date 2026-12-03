"""The run log: everything the tester saw and did, as JSON lines.

The agent loop (agent.py) writes a line per step and per issue; the run
command (F1.5) writes the meta line first, the fps lines and frame-rate
issues (F2.2) at the session's end, and the result line last. The
report (F3.2) is built from it and can be checked against it. Each line is
flushed as it's written, so a run that stops abruptly still leaves complete
lines. The Gemini API key is replaced with "[redacted]" wherever it appears,
before anything is written (NFR4). The watchdog (F2.1) writes issues from its
own thread, so writing a line is locked. Design: docs/design/F1.4.md.

Built for S1.4.5 (was S3.1.2); fps lines for S2.2.2; the write lock for S2.1.1;
a step's note for S1.4.6; note lines for S1.6.2; a step's target for S1.7.3; "stuck" for S1.7.4;
the result line's end_time for S3.3.1; a step's "retried" for S1.9.1; a step's "then" and
"dropped" for S1.10.3; call lines and a step's "reply" for S5.3.2 (the live feed).
Readers skip line types they don't know, so older and newer logs both read.
"""

import json
import os
import threading
from datetime import datetime
from pathlib import Path

from game_smoke_tester.controller import Action
from game_smoke_tester.vision import API_KEY_VARIABLE

REDACTED = "[redacted]"


class RunLog:
    """One run's log file, open while the with block runs. meta() must come first."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self._file = None
        self._started = False
        self._lock = threading.Lock()  # one line at a time: the watchdog writes from its thread

    def __enter__(self) -> RunLog:
        self._file = open(self.path, "w", encoding="utf-8", newline="\n")  # noqa: SIM115
        return self

    def __exit__(self, *exc) -> None:
        self._file.close()

    def meta(self, game: str, settings: dict, versions: dict) -> None:
        """The first line: which game, with what settings and versions, starting when."""
        if self._started:
            raise ValueError("the meta line is already written")
        self._started = True
        start_time = datetime.now().astimezone().isoformat(timespec="seconds")
        self._write(
            {
                "type": "meta",
                "game": game,
                "settings": settings,
                "versions": versions,
                "start_time": start_time,
            }
        )

    def step(
        self,
        at_s: float,
        screen_type: str,
        action: Action,
        reason: str,
        cost_usd: float,
        screenshot_file: str,
        problem: str | None,
        note: str | None = None,
        target: str | None = None,
        stuck: bool = False,
        retried: str | None = None,
        then: tuple[Action, ...] = (),
        dropped: str | None = None,
        reply: str | None = None,
    ) -> None:
        """One agent step. at_s is seconds since the game's session started.

        note, the model's note for this step (S1.4.6), and target, the target
        sent with its prompt (S1.7.3), are written only when given; "stuck":
        true only when its prompt had the stuck notice (S1.7.4); retried, the
        timeout that made the step ask the model again, only when there was one
        (S1.9.1); then, a move plan's further actions, and dropped, what was
        left out of the plan, only when there are any (S1.10.3); reply, the
        model's reply as received, only when there was one (S5.3.2).
        """
        fields = {k: v for k, v in vars(action).items() if v is not None}
        extra = {"note": note} if note is not None else {}
        if target is not None:
            extra["target"] = target
        if stuck:
            extra["stuck"] = True
        if retried is not None:
            extra["retried"] = retried
        if then:  # a move plan's further actions, in order (S1.10.3)
            extra["then"] = [{k: v for k, v in vars(a).items() if v is not None} for a in then]
        if dropped is not None:
            extra["dropped"] = dropped
        if reply is not None:
            extra["reply"] = reply
        self._write(
            {
                "type": "step",
                "at_s": at_s,
                "screen_type": screen_type,
                "action": fields,
                "reason": reason,
                "cost_usd": cost_usd,
                "screenshot_file": screenshot_file,
                "problem": problem,
                **extra,
            }
        )

    def call(self, at_s: float) -> None:
        """A model call is starting for the step at at_s; its step line follows when it ends.
        The live feed shows "asking the model" in between (S5.3.2)."""
        self._write({"type": "call", "at_s": at_s})

    def issue(self, at_s: float, kind: str, detail: dict) -> None:
        """A problem found in the game (crash, hang, frame drop...)."""
        self._write({"type": "issue", "at_s": at_s, "kind": kind, "detail": detail})

    def fps(self, at_s: float, fps: int, worst_frame_ms: float | None) -> None:
        """One second's frame rate: the frames that started in it, and the longest."""
        self._write({"type": "fps", "at_s": at_s, "fps": fps, "worst_frame_ms": worst_frame_ms})

    def note(self, text: str) -> None:
        """Something the tester did that isn't a game issue, such as ending a leftover."""
        self._write({"type": "note", "text": text})

    def result(self, outcome: str, calls: int, spent_usd: float, **detail) -> None:
        """The last line: how the game's session ended, the model calls made and their cost.

        It ends with end_time (local time with its offset, like the meta line's
        start_time), so the report can work out how long the run took (S3.3.1).
        """
        end_time = datetime.now().astimezone().isoformat(timespec="seconds")
        self._write(
            {
                "type": "result",
                "outcome": outcome,
                "calls": calls,
                "spent_usd": spent_usd,
                **detail,
                "end_time": end_time,
            }
        )

    def _write(self, record: dict) -> None:
        if not self._started:
            raise ValueError("write the meta line first")
        line = json.dumps(record, ensure_ascii=False)
        secret = os.environ.get(API_KEY_VARIABLE)
        if secret:
            line = line.replace(secret, REDACTED)
        with self._lock:
            self._file.write(line + "\n")
            self._file.flush()
