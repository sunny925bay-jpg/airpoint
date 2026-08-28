from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from airpoint.config import Settings


@dataclass
class ScreenPoint:
    x: int
    y: int
    timestamp_ms: int


class HistoryBuffer:
    """Ring buffer of recent cursor positions for click lag compensation (spec §4)."""

    def __init__(self, capacity_ms: int = 500) -> None:
        self._capacity_ms = capacity_ms
        self._buf: deque[ScreenPoint] = deque()

    def push(self, x: int, y: int, timestamp_ms: int) -> None:
        self._buf.append(ScreenPoint(x, y, timestamp_ms))
        while self._buf and timestamp_ms - self._buf[0].timestamp_ms > self._capacity_ms:
            self._buf.popleft()

    def at_lag(self, timestamp_ms: int, lag_ms: int = 120) -> ScreenPoint | None:
        """Position from lag_ms before now — used to compensate pinch displacement."""
        target = timestamp_ms - lag_ms
        best: ScreenPoint | None = None
        for pt in self._buf:
            if pt.timestamp_ms <= target:
                best = pt
            else:
                break
        return best


class Mapper:
    """Maps normalized camera coords → screen pixels.

    Active region remaps the usable portion of the camera frame to the full
    screen so the user doesn't need to move their hand to the frame edges.
    X is mirrored so movement matches intuition.
    """

    def __init__(self, settings: Settings, screen_w: int, screen_h: int) -> None:
        self._settings = settings
        self._screen_w = screen_w
        self._screen_h = screen_h
        self.history = HistoryBuffer()

    def map(self, nx: float, ny: float, timestamp_ms: int) -> tuple[int, int]:
        """Map normalized fingertip (0..1) to screen pixels, push to history."""
        s = self._settings

        nx = 1.0 - nx  # mirror x

        rx = (nx - s.active_region_x_min) / max(s.active_region_x_max - s.active_region_x_min, 1e-6)
        ry = (ny - s.active_region_y_min) / max(s.active_region_y_max - s.active_region_y_min, 1e-6)
        rx = max(0.0, min(1.0, rx))
        ry = max(0.0, min(1.0, ry))

        sx = int(rx * self._screen_w)
        sy = int(ry * self._screen_h)
        self.history.push(sx, sy, timestamp_ms)
        return sx, sy
