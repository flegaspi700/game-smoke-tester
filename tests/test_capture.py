"""Integration tests for game_smoke_tester.capture against the stand-in game (S1.4.1).

The stand-in game fills its window with one colour (STAND_IN_COLOUR), so a
capture of the content area should be that colour all over, title bar
excluded. Windows flash up while these run.
"""

import ctypes
import sys
from ctypes import wintypes
from pathlib import Path

import pytest

from game_smoke_tester.capture import NoFrame, WindowCapture
from game_smoke_tester.config import GameConfig
from game_smoke_tester.launcher import close, launch

STAND_IN_GAME = Path(__file__).parent / "stand_in_game.py"
STAND_IN_COLOUR = (30, 60, 90)
SW_MINIMIZE = 6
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
