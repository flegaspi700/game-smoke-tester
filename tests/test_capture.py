"""Integration tests for game_smoke_tester.capture against the stand-in game (S1.4.1).

The stand-in game fills its window with one colour (STAND_IN_COLOUR), so a
capture of the content area should be that colour all over, title bar
excluded. Windows flash up while these run. Built for S1.4.1; B2 regression test.
"""

import ctypes
import sys
import time
from ctypes import wintypes
from pathlib import Path

import pytest
from PIL import Image

from game_smoke_tester.capture import NoFrame, WindowCapture
from game_smoke_tester.config import GameConfig
from game_smoke_tester.launcher import close, launch

STAND_IN_GAME = Path(__file__).parent / "stand_in_game.py"
STAND_IN_COLOUR = (30, 60, 90)
SW_MINIMIZE = 6
SWP_NOSIZE, SWP_NOZORDER = 0x1, 0x4
user32 = ctypes.WinDLL("user32")
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]


@pytest.fixture
def game():
    """The stand-in game, launched and found; closed afterwards."""
    config = GameConfig(
        name="Stand-in game",
        app_id=None,
        command=[sys.executable, str(STAND_IN_GAME)],
        process=None,
    )
    launched = launch(config, timeout_s=30)
    yield launched
    close(launched, timeout_s=5)


def close_to(pixel, colour, tolerance=8) -> bool:
    return all(abs(a - b) <= tolerance for a, b in zip(pixel[:3], colour, strict=True))


# --- S1.4.1 AC1: the content area, scaled down to the size sent to the model ---


def test_capture_returns_the_content_area_scaled_to_the_model_size(game):
    """S1.4.1 AC1"""
    with WindowCapture(game.hwnd, max_width=400) as capture:
        image = capture.grab()

    assert not isinstance(image, NoFrame), image
    assert image.width == 400
    assert abs(image.height - 300) <= 2  # the stand-in's 800 x 600 content is 4:3
    corners = [
        (1, 1),
        (image.width - 2, 1),
        (1, image.height - 2),
        (image.width - 2, image.height - 2),
    ]
    for xy in [*corners, (image.width // 2, image.height // 2)]:
        assert close_to(image.getpixel(xy), STAND_IN_COLOUR), (xy, image.getpixel(xy))


def test_capture_is_never_wider_than_the_default_model_size(game):
    """S1.4.1 AC1 (default max width 1024; a smaller window isn't scaled up)"""
    with WindowCapture(game.hwnd) as capture:
        image = capture.grab()

    assert not isinstance(image, NoFrame), image
    assert image.width <= 1024
    assert abs(image.width / image.height - 4 / 3) < 0.02


def test_later_grabs_return_fresh_images(game):
    """S1.4.1 AC1 (edge: grabbing twice gives two separate images)"""
    with WindowCapture(game.hwnd, max_width=200) as capture:
        first, second = capture.grab(), capture.grab()

    assert not isinstance(first, NoFrame) and not isinstance(second, NoFrame)
    assert first is not second


# --- S1.4.1 AC2: minimised or closed gives "no frame" with the reason ---


def test_minimised_window_gives_no_frame_with_the_reason(game):
    """S1.4.1 AC2 (minimised)"""
    with WindowCapture(game.hwnd) as capture:
        assert not isinstance(capture.grab(), NoFrame)
        user32.ShowWindow(game.hwnd, SW_MINIMIZE)
        result = capture.grab()

    assert result == NoFrame("window minimised")


def test_closed_window_gives_no_frame_with_the_reason(game):
    """S1.4.1 AC2 (closed)"""
    with WindowCapture(game.hwnd) as capture:
        assert not isinstance(capture.grab(), NoFrame)
        close(game)
        result = capture.grab()

    assert result == NoFrame("window closed")


def test_window_that_no_longer_exists_gives_no_frame_without_raising(game):
    """S1.4.1 AC2 (edge: the window is gone before capture starts)"""
    close(game)

    with WindowCapture(game.hwnd) as capture:
        result = capture.grab()

    assert result == NoFrame("window closed")


def test_crop_has_no_window_border_wherever_the_window_is(game):
    """B2 (regression): no line of window border along any edge of the content area,
    at window positions whose display-scaling rounding differs (even and odd)"""
    user32.SetWindowPos.argtypes = [
        wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.UINT,
    ]  # fmt: skip
    blue_bgr = STAND_IN_COLOUR[::-1]
    for x, y in [(100, 100), (101, 101), (333, 222), (334, 223)]:
        user32.SetWindowPos(game.hwnd, None, x, y, 0, 0, SWP_NOSIZE | SWP_NOZORDER)
        time.sleep(0.5)
        with WindowCapture(game.hwnd) as capture:
            pixels = capture.latest_content()
        assert not isinstance(pixels, NoFrame), pixels
        height, width = pixels.shape[:2]
        # The middle of every edge (where a border line shows), and 16 px in from each
        # corner: Windows 11 rounds window corners over the picture itself.
        edges = [
            (0, width // 2),
            (height - 1, width // 2),
            (height // 2, 0),
            (height // 2, width - 1),
        ]
        corners = [(16, 16), (16, width - 17), (height - 17, 16), (height - 17, width - 17)]
        for row, column in edges + corners:
            assert close_to(pixels[row, column][:3], blue_bgr, tolerance=12), (
                (x, y),
                (row, column),
                tuple(int(v) for v in pixels[row, column]),
            )


# --- S1.7.4 AC4: how much the screen changed between two frames (unit tests, no window) ---


def test_identical_frames_have_no_change():
    """S1.7.4 AC4"""
    from game_smoke_tester.capture import changed_share

    frame = Image.new("RGB", (1024, 639), (40, 120, 200))
    frame.paste((250, 250, 250), (100, 100, 300, 200))

    assert changed_share(frame, frame.copy()) == 0.0


def test_two_black_frames_have_no_change():
    """S1.7.4 AC4 (a black or blank frame, without an error)"""
    from game_smoke_tester.capture import changed_share

    black = Image.new("RGB", (1024, 639), (0, 0, 0))

    assert changed_share(black, black.copy()) == 0.0


def test_a_black_frame_after_a_lit_one_is_a_large_change():
    """S1.7.4 AC4"""
    from game_smoke_tester.capture import changed_share

    lit = Image.new("RGB", (1024, 639), (180, 180, 180))
    black = Image.new("RGB", (1024, 639), (0, 0, 0))

    assert changed_share(lit, black) > 0.9


def test_change_is_the_share_of_the_picture_that_moved():
    """S1.7.4 AC1 (what "changed under 10% of the screen" measures)"""
    from game_smoke_tester.capture import changed_share

    before = Image.new("RGB", (1024, 640), (60, 60, 60))
    after = before.copy()
    after.paste((220, 220, 220), (0, 0, 256, 640))  # the left quarter

    assert changed_share(before, after) == pytest.approx(0.25, abs=0.02)


def test_a_small_brightness_shift_is_not_change():
    """S1.7.4 AC4 (JPEG noise and flicker of a few levels don't count; tolerance 16 of 255)"""
    from game_smoke_tester.capture import changed_share

    before = Image.new("RGB", (1024, 639), (100, 100, 100))
    after = Image.new("RGB", (1024, 639), (110, 110, 110))

    assert changed_share(before, after) == 0.0


def test_frames_of_different_sizes_are_compared_without_error():
    """S1.7.4 AC4 (edge: the window was resized between steps; tiny frames)"""
    from game_smoke_tester.capture import changed_share

    big = Image.new("RGB", (1024, 639), (90, 90, 90))
    small = Image.new("RGB", (3, 2), (90, 90, 90))

    assert changed_share(big, small) == 0.0
