"""A stand-in for ffmpeg that takes frames slower than real time (B5).

Run as `python tests/slow_encoder.py <frame bytes> <frames per second>`.
It reads one frame's bytes from stdin, then sleeps, so it takes about
<frames per second> frames a second, like NVENC on a GPU the game keeps
busy. It writes no video. Ends at the end of its input. Built for B5.
"""

import sys
import time


def main() -> None:
    frame_bytes = int(sys.argv[1])
    frame_s = 1 / float(sys.argv[2])
    while sys.stdin.buffer.read(frame_bytes):
        time.sleep(frame_s)


if __name__ == "__main__":
    main()
