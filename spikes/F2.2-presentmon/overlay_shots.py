"""Manual-check helper for F2.2: screenshots of the whole primary screen, on a timer.

Run beside a real run to capture the Xbox Game Bar Performance widget, so its
60-second FPS average can be read afterwards and compared with the report
(docs/manual-tests.md, F2.2). Each file is named with the clock time it was
taken (HH-MM-SS.png). Uses windows-capture (already a dependency) on the
monitor, not a window. The app never imports this.

uv run python spikes/F2.2-presentmon/overlay_shots.py <out folder> [count] [interval_s]
"""

import sys
import threading
import time
from pathlib import Path

import cv2
from windows_capture import WindowsCapture


def screenshot(path: Path, timeout_s: float = 5) -> bool:
    """Save one frame of the primary monitor to path; False if none arrived in time."""
    done = threading.Event()
    capture = WindowsCapture(cursor_capture=False, draw_border=False)

    @capture.event
    def on_frame_arrived(frame, capture_control):
        cv2.imwrite(str(path), frame.frame_buffer)
        done.set()
        capture_control.stop()

    @capture.event
    def on_closed():
        done.set()

    capture.start_free_threaded()
    return done.wait(timeout_s) and path.exists()


def main() -> int:
    out = Path(sys.argv[1])
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    interval_s = float(sys.argv[3]) if len(sys.argv) > 3 else 30
    out.mkdir(parents=True, exist_ok=True)
    for n in range(count):
        path = out / f"{time.strftime('%H-%M-%S')}.png"
        print(path, "saved" if screenshot(path) else "FAILED", flush=True)
        if n < count - 1:
            time.sleep(interval_s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
