"""Capture the game window's picture for the vision model.

The agent loop (agent.py) opens a WindowCapture on the window the launcher
found and calls grab() once per step. Frames come from Windows Graphics
Capture through windows-capture (decisions 2026-11-24, language and stack),
which keeps delivering them on its own thread; this keeps only the latest.
grab() crops it to the window's content area (no title bar or borders) and
scales it down for the model. A minimised or closed window gives a NoFrame
with the reason instead of an error. Design: docs/design/F1.4.md.
changed_share() measures how much of the picture changed between two frames;
the agent's stuck rule uses it (S1.7.4, docs/design/F1.7.md).

Built for S1.4.1; latest_content() and 30 frames a second for S3.1.1; edge trim for B2;
changed_share() for S1.7.4.
"""

import contextlib
import ctypes
import threading
from ctypes import wintypes
from dataclasses import dataclass

import numpy
from PIL import Image, ImageChops
from windows_capture import WindowsCapture

DEFAULT_MAX_WIDTH = 1024
FRAME_INTERVAL_MS = 33  # about 30 frames a second, for the video (F3.1)
FIRST_FRAME_WAIT_S = 2
DWMWA_EXTENDED_FRAME_BOUNDS = 9
PER_MONITOR_AWARE_V2 = ctypes.c_void_p(-4)  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
# Pixels trimmed off every edge of the content area (B2): the window bounds and the client
# origin can round a pixel apart under display scaling, and a game Windows stretches for
# scaling has its outermost pixels blended with the window frame.
EDGE_TRIM = 2
# changed_share() compares shrunk grey copies, which smooths out JPEG noise; a pixel
# counts as changed when its brightness moved by more than the tolerance. Both
# measured on saved runs (spikes/F1.7-frame-change, decisions 2026-11-26, stuck rule).
CHANGE_SIZE = (128, 80)
CHANGE_TOLERANCE = 16  # of 255

user32 = ctypes.WinDLL("user32")
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsIconic.argtypes = [wintypes.HWND]
user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
user32.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
dwmapi = ctypes.WinDLL("dwmapi")
dwmapi.DwmGetWindowAttribute.argtypes = [
    wintypes.HWND,
    wintypes.DWORD,
    ctypes.c_void_p,
    wintypes.DWORD,
]


@dataclass(frozen=True)
class NoFrame:
    """No picture this time, and why: window minimised, window closed, no frame yet."""

    reason: str


class WindowCapture:
    """Captures one window while the with block runs. grab() returns its latest picture."""

    def __init__(self, hwnd: int, max_width: int = DEFAULT_MAX_WIDTH):
        self.hwnd = hwnd
        self.max_width = max_width
        self._lock = threading.Lock()
        self._latest: numpy.ndarray | None = None  # BGRA, height x width x 4
        self._first_frame = threading.Event()
        self._closed = False
        self._failure: str | None = None
        self._control = None

    def __enter__(self) -> WindowCapture:
        if not user32.IsWindow(self.hwnd):
            self._failure = "window closed"
            return self
        capture = WindowsCapture(
            cursor_capture=False,
            draw_border=False,
            minimum_update_interval=FRAME_INTERVAL_MS,
            window_hwnd=self.hwnd,
        )

        @capture.event
        def on_frame_arrived(frame, capture_control):
            # The buffer belongs to the capture thread: copy it before returning.
            with self._lock:
                self._latest = frame.frame_buffer.copy()
            self._first_frame.set()

        @capture.event
        def on_closed():
            self._closed = True

        try:
            self._control = capture.start_free_threaded()
        except Exception as error:  # windows-capture raises on a window it can't capture
            self._failure = f"capture failed: {error}"
        return self

    def __exit__(self, *exc) -> None:
        if self._control is not None:
            # stop() raises if the capture already ended because the window closed.
            with contextlib.suppress(Exception):
                self._control.stop()

    def grab(self) -> Image.Image | NoFrame:
        """The window's content area as an RGB image at most max_width wide, or a NoFrame."""
        pixels = self.latest_content()
        if isinstance(pixels, NoFrame):
            return pixels
        rgb = numpy.ascontiguousarray(pixels[:, :, 2::-1])  # BGRA -> RGB
        return scale_down(Image.fromarray(rgb, "RGB"), self.max_width)

    def latest_content(self) -> numpy.ndarray | NoFrame:
        """The latest frame's content area at full size, as BGRA pixels, or a NoFrame.

        The recorder (recorder.py) calls it 30 times a second. Waits up to
        FIRST_FRAME_WAIT_S for the first frame.
        """
        if self._failure:
            return NoFrame(self._failure)
        if self._closed or not user32.IsWindow(self.hwnd):
            return NoFrame("window closed")
        if user32.IsIconic(self.hwnd):
            return NoFrame("window minimised")
        if not self._first_frame.wait(FIRST_FRAME_WAIT_S):
            return NoFrame("no frame yet")
        with self._lock:
            frame = self._latest
        return content_pixels(frame, self.hwnd)


def content_pixels(frame: numpy.ndarray, hwnd: int) -> numpy.ndarray:
    """Cut the title bar and borders off a BGRA window frame; returns the BGRA content area.

    A window capture covers the window's visible bounds. The content (client)
    area's offset inside them is measured in physical pixels, like the frame,
    by making this thread DPI-aware just for the measurement.
    """
    left, top, width, height = content_box(hwnd)
    frame_height, frame_width = frame.shape[:2]
    right = min(left + width - EDGE_TRIM, frame_width)
    bottom = min(top + height - EDGE_TRIM, frame_height)
    left, top = max(left + EDGE_TRIM, 0), max(top + EDGE_TRIM, 0)
    if right <= left or bottom <= top:  # couldn't measure: keep the whole frame
        left, top, right, bottom = 0, 0, frame_width, frame_height
    return frame[top:bottom, left:right]


def content_box(hwnd: int) -> tuple[int, int, int, int]:
    """(left, top, width, height) of hwnd's content area inside its visible bounds, physical px."""
    previous = user32.SetThreadDpiAwarenessContext(PER_MONITOR_AWARE_V2)
    try:
        bounds = wintypes.RECT()
        dwmapi.DwmGetWindowAttribute(
            hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(bounds), ctypes.sizeof(bounds)
        )
        client = wintypes.RECT()
        user32.GetClientRect(hwnd, ctypes.byref(client))
        origin = wintypes.POINT(0, 0)
        user32.ClientToScreen(hwnd, ctypes.byref(origin))
    finally:
        user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(previous))
    return origin.x - bounds.left, origin.y - bounds.top, client.right, client.bottom


def changed_share(before: Image.Image, after: Image.Image) -> float:
    """The share of the picture (0 to 1) that changed from before to after.

    Both are shrunk to grey CHANGE_SIZE first, so frames of any size compare
    without error. Identical frames, and two black ones, give 0.
    """
    small = [
        image.convert("L").resize(CHANGE_SIZE, Image.Resampling.BILINEAR)
        for image in (before, after)
    ]
    histogram = ImageChops.difference(*small).histogram()
    return sum(histogram[CHANGE_TOLERANCE + 1 :]) / (CHANGE_SIZE[0] * CHANGE_SIZE[1])


def scale_down(image: Image.Image, max_width: int) -> Image.Image:
    """image shrunk to max_width wide, keeping its shape; never scaled up."""
    if image.width <= max_width:
        return image
    height = max(1, round(image.height * max_width / image.width))
    return image.resize((max_width, height), Image.Resampling.LANCZOS)
