from __future__ import annotations

import math


class _LowPassFilter:
    def __init__(self) -> None:
        self._value: float = 0.0
        self._initialized = False

    def filter(self, value: float, alpha: float) -> float:
        if not self._initialized:
            self._value = value
            self._initialized = True
        else:
            self._value = alpha * value + (1.0 - alpha) * self._value
        return self._value

    @property
    def value(self) -> float:
        return self._value

    @property
    def initialized(self) -> bool:
        return self._initialized


class OneEuroFilter:
    """One Euro filter (Casiez, Roussel & Vogel, CHI 2012).

    Reduces jitter when still without introducing lag when moving fast.
    Operates on a single scalar; create one instance per axis.
    """

    def __init__(
        self,
        min_cutoff: float = 1.0,
        beta: float = 0.007,
        d_cutoff: float = 1.0,
    ) -> None:
        self._min_cutoff = min_cutoff
        self._beta = beta
        self._d_cutoff = d_cutoff
        self._x = _LowPassFilter()
        self._dx = _LowPassFilter()
        self._last_t: float | None = None

    def filter(self, value: float, timestamp: float) -> float:
        """Filter value at the given timestamp (seconds). Returns filtered value."""
        if self._last_t is None:
            self._last_t = timestamp
            return self._x.filter(value, 1.0)

        dt = max(timestamp - self._last_t, 1e-6)
        self._last_t = timestamp
        rate = 1.0 / dt

        prev = self._x.value if self._x.initialized else value
        dx = (value - prev) * rate
        edx = self._dx.filter(dx, _alpha(self._d_cutoff, rate))

        cutoff = self._min_cutoff + self._beta * abs(edx)
        return self._x.filter(value, _alpha(cutoff, rate))

    def reset(self) -> None:
        self._x = _LowPassFilter()
        self._dx = _LowPassFilter()
        self._last_t = None


def _alpha(cutoff: float, rate: float) -> float:
    tau = 1.0 / (2.0 * math.pi * cutoff)
    te = 1.0 / rate
    return 1.0 / (1.0 + tau / te)
