"""The stand-in game: a small pygame-ce window that tests launch, watch and close.

Tests start it through the launcher (game_smoke_tester/launcher.py) instead of
a real game, and its options make it misbehave on demand. Later features add
options (controller input, frame rate, freezing, going black).
Decision: 2026-11-24, stand-in game. Built for S1.2.2; --flash-after for S3.1.1;
--direct3d for S2.2.1; --hang-after and --hang-for for S2.1.2; --animate, --freeze-*
and --black-* for F2.3; --frame-log for B12.

Options:
    --window-delay S   wait S seconds before opening the window
    --no-window        never open a window; just keep running
    --ignore-close     ignore requests to close the window
    --exit-after S     exit by itself after S seconds (exit code 3)
    --via-helper       start a copy of itself without this option, then exit,
                       the way GameLaunchHelper.exe starts a Game Pass game
    --tag TEXT         ignored; lets a test find its own processes
    --flash-after S    turn the window red S seconds after it opens (a visible event)
    --direct3d         draw through SDL's Direct3D renderer (pygame's SCALED window)
                       instead of in software, so PresentMon sees its frames
    --hang-after S     stop taking window messages S seconds after the window opens,
                       so Windows calls it "Not Responding" 5 s later
    --hang-for S       ...for S seconds, then carry on (default: for good)
    --animate          draw a white bar moving across, so the picture keeps changing
    --freeze-after S   stop changing the picture S seconds after the window opens,
                       while still taking window messages (not a hang)
    --freeze-for S     ...for S seconds, then carry on (default: for good)
    --black-after S    draw only black S seconds after the window opens
    --black-for S      ...for S seconds, then carry on (default: for good)
    --frame-log PATH   write a line per second to PATH: the second since the window
                       opened, the frames flipped in it, and the slowest flip in ms
                       (B12: did the game stop presenting, or did PresentMon miss them?)
"""

import argparse
import os
import subprocess
import sys
import time

WINDOW_SIZE = (800, 600)
BLUE = (30, 60, 90)
RED = (200, 30, 30)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
BAR_WIDTH = 80
BAR_SPEED_PX_S = 200  # a 0.5 s apart pair of pictures differs over about 20% of the window
FRAMES_PER_SECOND = 60
EXIT_CODE_BY_ITSELF = 3


def main() -> int:
    parser = argparse.ArgumentParser(description="Stand-in game for tests.")
    parser.add_argument("--window-delay", type=float, default=0.0)
    parser.add_argument("--no-window", action="store_true")
    parser.add_argument("--ignore-close", action="store_true")
    parser.add_argument("--exit-after", type=float, default=None)
    parser.add_argument("--via-helper", action="store_true")
    parser.add_argument("--tag", default="")
    parser.add_argument("--flash-after", type=float, default=None)
    parser.add_argument("--direct3d", action="store_true")
    parser.add_argument("--hang-after", type=float, default=None)
    parser.add_argument("--hang-for", type=float, default=None)
    parser.add_argument("--animate", action="store_true")
    parser.add_argument("--freeze-after", type=float, default=None)
    parser.add_argument("--freeze-for", type=float, default=None)
    parser.add_argument("--black-after", type=float, default=None)
    parser.add_argument("--black-for", type=float, default=None)
    parser.add_argument("--frame-log", default=None)
    args = parser.parse_args()

    if args.via_helper:
        game_args = [arg for arg in sys.argv[1:] if arg != "--via-helper"]
        subprocess.Popen([sys.executable, __file__, *game_args])
        return 0

    started = time.monotonic()

    def time_to_exit() -> bool:
        return args.exit_after is not None and time.monotonic() - started >= args.exit_after

    if args.no_window:
        while not time_to_exit():
            time.sleep(0.1)
        return EXIT_CODE_BY_ITSELF

    while time.monotonic() - started < args.window_delay:
        if time_to_exit():
            return EXIT_CODE_BY_ITSELF
        time.sleep(0.05)

    os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
    import pygame

    pygame.init()
    # PresentMon sees only frames presented through Direct3D and the like; pygame's
    # default window is drawn with GDI, so its frames are unseen (spike, 2026-11-25).
    flags = pygame.SCALED if args.direct3d else 0
    screen = pygame.display.set_mode(WINDOW_SIZE, flags)
    pygame.display.set_caption("Stand-in game")
    clock = pygame.time.Clock()
    opened = time.monotonic()
    frame_log = FrameLog(args.frame_log, opened) if args.frame_log else None
    hang_done = False

    def flip() -> None:
        flip_started = time.monotonic()
        pygame.display.flip()
        if frame_log:
            frame_log.flipped(flip_started, time.monotonic() - flip_started)

    try:
        while True:
            hang_due = args.hang_after is not None and time.monotonic() - opened >= args.hang_after
            if hang_due and not hang_done:
                hang(args.hang_for)
                hang_done = True
            for event in pygame.event.get():
                if event.type == pygame.QUIT and not args.ignore_close:
                    return 0
            if time_to_exit():
                return EXIT_CODE_BY_ITSELF
            since_open = time.monotonic() - opened
            if during(since_open, args.black_after, args.black_for):
                screen.fill(BLACK)
                flip()
            elif not during(since_open, args.freeze_after, args.freeze_for):
                flashing = args.flash_after is not None and since_open >= args.flash_after
                screen.fill(RED if flashing else BLUE)
                if args.animate:
                    x = int(since_open * BAR_SPEED_PX_S) % (WINDOW_SIZE[0] + BAR_WIDTH) - BAR_WIDTH
                    pygame.draw.rect(screen, WHITE, (x, 0, BAR_WIDTH, WINDOW_SIZE[1]))
                flip()
            # Frozen: nothing is drawn or presented, but window messages are still taken.
            clock.tick(FRAMES_PER_SECOND)
            if frame_log:
                frame_log.tick(time.monotonic())
    finally:
        if frame_log:
            frame_log.close()
        pygame.quit()


class FrameLog:
    """Counts the frames flipped in each second since the window opened, and the slowest
    flip, and writes a line per second as soon as it's over (B12's diagnostic)."""

    def __init__(self, path: str, opened: float):
        self._file = open(path, "w", encoding="utf-8")  # noqa: SIM115
        self._opened = opened
        self._second = 0
        self._flips = 0
        self._slowest_s = 0.0

    def flipped(self, at: float, took_s: float) -> None:
        self.tick(at)
        self._flips += 1
        self._slowest_s = max(self._slowest_s, took_s)

    def tick(self, now: float) -> None:
        """Write out every whole second that has ended by now, empty ones included."""
        while now - self._opened >= self._second + 1:
            self._file.write(f"{self._second} {self._flips} {self._slowest_s * 1000:.1f}\n")
            self._file.flush()
            self._second, self._flips, self._slowest_s = self._second + 1, 0, 0.0

    def close(self) -> None:
        self._file.close()


def during(now_s: float, after_s: float | None, for_s: float | None) -> bool:
    """True from after_s for for_s seconds (for good if for_s is None); never if after_s is None."""
    if after_s is None or now_s < after_s:
        return False
    return for_s is None or now_s < after_s + for_s


def hang(seconds: float | None) -> None:
    """Take no window messages for seconds (None: for good), like a game stuck in a loop."""
    if seconds is not None:
        time.sleep(seconds)
        return
    while True:
        time.sleep(1)


if __name__ == "__main__":
    sys.exit(main())
