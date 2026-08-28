from __future__ import annotations

from typing import Callable

from pynput import keyboard

# Keys that need angle-bracket wrapping in pynput combo syntax
_SPECIAL = {
    "ctrl", "alt", "shift", "cmd", "super", "space", "enter", "tab", "esc",
    "backspace", "delete", "home", "end", "pageup", "pagedown",
    "up", "down", "left", "right",
    *(f"f{i}" for i in range(1, 13)),
}


def _to_pynput(combo: str) -> str:
    """Convert 'ctrl+alt+shift+space' → '<ctrl>+<alt>+<shift>+<space>'."""
    parts = [p.strip().lower() for p in combo.split("+")]
    return "+".join(f"<{p}>" if (p in _SPECIAL or len(p) > 1) else p for p in parts)


class GlobalHotkey:
    """OS-level hotkey registered with the system, fires even when another app has focus.

    Uses pynput GlobalHotKeys which runs its own listener thread internally.
    """

    def __init__(self, combo: str, callback: Callable[[], None]) -> None:
        self._pynput_combo = _to_pynput(combo)
        self._callback = callback
        self._listener: keyboard.GlobalHotKeys | None = None

    def start(self) -> None:
        self._listener = keyboard.GlobalHotKeys({self._pynput_combo: self._callback})
        self._listener.start()

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.stop()
            self._listener = None

    @property
    def combo(self) -> str:
        return self._pynput_combo
