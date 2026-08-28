from __future__ import annotations

from enum import Enum, auto
from typing import Callable


class AppState(Enum):
    OFF = auto()
    ARMED = auto()
    LIVE = auto()


# Which transitions are valid
_VALID: dict[AppState, set[AppState]] = {
    AppState.OFF:   {AppState.ARMED},
    AppState.ARMED: {AppState.OFF, AppState.LIVE},
    AppState.LIVE:  {AppState.ARMED, AppState.OFF},
}


class StateMachine:
    """Single source of truth for app state. All transitions go through here.

    The kill switch bypasses validation so it always works regardless of state.
    """

    def __init__(self, on_change: Callable[[AppState], None]) -> None:
        self._state = AppState.OFF
        self._on_change = on_change

    @property
    def state(self) -> AppState:
        return self._state

    def transition(self, new_state: AppState) -> bool:
        """Request a transition. Returns False if not valid from current state."""
        if new_state == self._state:
            return False
        if new_state not in _VALID.get(self._state, set()):
            return False
        self._state = new_state
        self._on_change(new_state)
        return True

    def kill(self) -> None:
        """Kill switch — unconditionally drops to OFF from any state."""
        if self._state != AppState.OFF:
            self._state = AppState.OFF
            self._on_change(AppState.OFF)
