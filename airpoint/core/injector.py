from __future__ import annotations

import time

from pynput.mouse import Button, Controller as MouseController

_MAX_CLICKS_PER_SEC = 8


class _RateLimiter:
    def __init__(self, max_per_sec: int) -> None:
        self._interval = 1.0 / max(max_per_sec, 1)
        self._last = 0.0

    def allow(self) -> bool:
        now = time.monotonic()
        if now - self._last >= self._interval:
            self._last = now
            return True
        return False


class CursorInjector:
    """Injects OS-level mouse events via pynput.

    Clicks are rate-limited to MAX_CLICKS_PER_SEC. Any rate above that is
    a bug, not a user — per spec §3.
    """

    MAX_CLICKS_PER_SEC = _MAX_CLICKS_PER_SEC

    def __init__(self) -> None:
        self._mouse = MouseController()
        self._rate = _RateLimiter(_MAX_CLICKS_PER_SEC)

    def move(self, x: int, y: int) -> None:
        self._mouse.position = (x, y)

    def left_click(self, x: int | None = None, y: int | None = None) -> bool:
        """Click at (x, y) if given, else at current position. Rate-limited."""
        if not self._rate.allow():
            return False
        if x is not None and y is not None:
            self._mouse.position = (x, y)
        self._mouse.click(Button.left)
        return True

    def right_click(self, x: int | None = None, y: int | None = None) -> bool:
        if not self._rate.allow():
            return False
        if x is not None and y is not None:
            self._mouse.position = (x, y)
        self._mouse.click(Button.right)
        return True
