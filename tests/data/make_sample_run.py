"""Make tests/data/sample_run/: a small run folder for the report's tests and manual checks.

One game, "Sample game", with what a real run will have once the
watchdogs (F2.1) and frame times (F2.2) exist: steps, FPS lines, a hang
and a stutter, an FPS summary, two screenshots and a 3 s test-pattern
video (from the bundled ffmpeg). One step's reason holds HTML-like text,
to show escaping. Run it to remake the folder:

    uv run python tests/data/make_sample_run.py

Built for S3.2.2.
"""

import json
import subprocess
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw

RUN = Path(__file__).parent / "sample_run"
GAME = RUN / "1-sample-game"


def main() -> None:
    GAME.mkdir(parents=True, exist_ok=True)
    for n, colour in [(1, (30, 60, 90)), (2, (200, 30, 30))]:
        image = Image.new("RGB", (320, 180), colour)
        ImageDraw.Draw(image).text((10, 10), f"step {n}", fill=(255, 255, 255))
        image.save(GAME / f"step_{n:04}.jpg", quality=70)

    subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc=size=320x240:rate=30", "-t", "3",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(GAME / "video.mp4"),
        ],
        check=True,
    )  # fmt: skip

    lines = [
        {"type": "meta", "game": "Sample game", "start_time": "2026-11-24T16:00:00-05:00",
         "settings": {"play_time_min": 0.05, "menu_timeout_min": 1, "cost_cap_usd": 2.0,
                      "model": "gemini-3.8-flash"},
         "versions": {"tester": "0.1.0", "python": "3.14.7"}},
        {"type": "step", "at_s": 0.0, "screen_type": "menu",
         "action": {"kind": "press", "button": "a"},
         "reason": "Title screen: press A to start.", "cost_usd": 0.003,
         "screenshot_file": "step_0001.jpg", "problem": None},
        {"type": "step", "at_s": 1.0, "screen_type": "gameplay",
         "action": {"kind": "stick", "stick": "left", "direction": "up", "duration_s": 1.0},
         "reason": "In the game: walk forward <toward the door> & look around.", "cost_usd": 0.003,
         "screenshot_file": "step_0002.jpg", "problem": None},
        {"type": "step", "at_s": 2.0, "screen_type": "gameplay",
         "action": {"kind": "wait", "duration_s": 1},
         "reason": "", "cost_usd": 0.0, "screenshot_file": None,
         "problem": "no frame: window minimised"},
        *({"type": "fps", "at_s": float(s), "fps": fps, "worst_frame_ms": worst}
          for s, fps, worst in [(1, 59.8, 18.2), (2, 27.5, 61.0)]),
        {"type": "issue", "at_s": 1.5, "kind": "hang", "detail": {"duration_s": 1.2}},
        {"type": "issue", "at_s": 2.2, "kind": "stutter", "detail": {"frame_ms": 61.0}},
        {"type": "result", "outcome": "played", "calls": 2, "spent_usd": 0.006,
         "reached_gameplay_after_s": 1.0, "played_s": 2.0, "video": "video.mp4",
         "fps": {"average": 43.7, "low_1pct": 27.5, "stutters": 1}},
    ]  # fmt: skip
    with open(GAME / "run_log.jsonl", "w", encoding="utf-8", newline="\n") as file:
        for line in lines:
            file.write(json.dumps(line, ensure_ascii=False) + "\n")
    print(f"Wrote {RUN}")


if __name__ == "__main__":
    main()
