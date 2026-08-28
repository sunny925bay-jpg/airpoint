from __future__ import annotations

from pynput.mouse import Button, Controller as Mouse

_mouse = Mouse()


def double_click() -> None:
    _mouse.click(Button.left, 2)


def drag_start() -> None:
    _mouse.press(Button.left)


def drag_end() -> None:
    _mouse.release(Button.left)


def scroll(dy: int) -> None:
    """dy > 0 = up, dy < 0 = down."""
    _mouse.scroll(0, dy)
