"""Mouse output. No MediaPipe dependency.

MouseCtrl drives the real cursor through pynput. DryRunMouse has the same methods
but only prints; pynput is not even imported when it is used.

Call enable_dpi_awareness() before creating either one. Without it Windows reports
a scaled-down screen size and cursor positions are wrong on scaled displays.
"""

import ctypes
from typing import Tuple

PROCESS_PER_MONITOR_DPI_AWARE = 2
_SM_CXSCREEN, _SM_CYSCREEN = 0, 1


def enable_dpi_awareness() -> int:
    """Request per-monitor awareness and return the level actually in effect."""
    shcore = ctypes.windll.shcore
    shcore.SetProcessDpiAwareness(PROCESS_PER_MONITOR_DPI_AWARE)
    level = ctypes.c_int(-1)
    shcore.GetProcessDpiAwareness(None, ctypes.byref(level))
    return level.value


def screen_size() -> Tuple[int, int]:
    """Primary monitor size in pixels."""
    metrics = ctypes.windll.user32.GetSystemMetrics
    return metrics(_SM_CXSCREEN), metrics(_SM_CYSCREEN)


class MouseCtrl:
    """Real mouse. Positions are 0..1 fractions of the primary monitor."""

    def __init__(self) -> None:
        from pynput.mouse import Button, Controller

        self._mouse = Controller()
        self._left = Button.left
        self._right = Button.right
        self._held = False
        self._width, self._height = screen_size()

    def position(self) -> Tuple[float, float]:
        x, y = self._mouse.position
        return x / (self._width - 1), y / (self._height - 1)

    def move(self, u: float, v: float) -> None:
        self._mouse.position = (round(u * (self._width - 1)), round(v * (self._height - 1)))

    def click(self) -> None:
        self._mouse.click(self._left, 1)

    def double_click(self) -> None:
        self._mouse.click(self._left, 2)

    def right_click(self) -> None:
        self._mouse.click(self._right, 1)

    def press(self) -> None:
        if not self._held:
            self._mouse.press(self._left)
            self._held = True

    def release(self) -> None:
        if self._held:
            self._mouse.release(self._left)
            self._held = False

    def scroll(self, steps: int) -> None:
        self._mouse.scroll(0, steps)

    def zoom(self, steps: int) -> None:
        from pynput.keyboard import Key, Controller as KeyboardController
        kb = KeyboardController()
        with kb.pressed(Key.ctrl):
            self._mouse.scroll(0, steps)

    def nav_switch(self, direction: int) -> None:
        """Switch windows: direction=1 (next), direction=-1 (previous)."""
        from pynput.keyboard import Key, Controller as KeyboardController
        kb = KeyboardController()
        if direction > 0:
            with kb.pressed(Key.alt):
                kb.tap(Key.tab)
        else:
            with kb.pressed(Key.alt):
                with kb.pressed(Key.shift):
                    kb.tap(Key.tab)


class DryRunMouse:
    """Same interface as MouseCtrl, but never touches the OS mouse."""

    def __init__(self) -> None:
        self._position = (0.5, 0.5)
        self._held = False

    def _log(self, action: str) -> None:
        print(f"[dry-run] would {action}", flush=True)

    def position(self) -> Tuple[float, float]:
        return self._position

    def move(self, u: float, v: float) -> None:
        self._position = (u, v)

    def click(self) -> None:
        self._log("click")

    def double_click(self) -> None:
        self._log("double-click")

    def right_click(self) -> None:
        self._log("right-click")

    def press(self) -> None:
        self._held = True
        self._log("press and hold (drag start)")

    def release(self) -> None:
        if self._held:
            self._held = False
            self._log("release (drag end)")

    def scroll(self, steps: int) -> None:
        self._log(f"scroll {steps:+d}")

    def zoom(self, steps: int) -> None:
        self._log(f"zoom {steps:+d}")

    def nav_switch(self, direction: int) -> None:
        self._log(f"nav_switch {'next' if direction > 0 else 'prev'}")
