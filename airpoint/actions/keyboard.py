from __future__ import annotations

from pynput.keyboard import Controller as Keyboard, HotKey

_kb = Keyboard()

# Keys that need angle-bracket wrapping (mirrors hotkey.py)
_SPECIAL = {
    "ctrl", "alt", "shift", "cmd", "super", "space", "enter", "tab", "esc",
    "backspace", "delete", "home", "end", "pageup", "pagedown",
    "up", "down", "left", "right",
    *(f"f{i}" for i in range(1, 13)),
}


def _to_pynput(combo: str) -> str:
    parts = [p.strip().lower() for p in combo.split("+")]
    return "+".join(f"<{p}>" if (p in _SPECIAL or len(p) > 1) else p for p in parts)


def send_hotkey(combo: str) -> None:
    """Press and release a key combination, e.g. 'ctrl+tab' or 'ctrl+shift+t'."""
    combo = combo.strip()
    if not combo:
        return
    try:
        keys = HotKey.parse(_to_pynput(combo))
        for k in keys:
            _kb.press(k)
        for k in reversed(keys):
            _kb.release(k)
    except Exception:
        pass
