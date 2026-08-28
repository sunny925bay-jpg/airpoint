from __future__ import annotations

from pynput.keyboard import Controller as Keyboard, Key

_kb = Keyboard()


def _tap(key: Key) -> None:
    _kb.press(key)
    _kb.release(key)


def play_pause() -> None:
    _tap(Key.media_play_pause)


def next_track() -> None:
    _tap(Key.media_next)


def prev_track() -> None:
    _tap(Key.media_previous)


def volume_up() -> None:
    _tap(Key.media_volume_up)


def volume_down() -> None:
    _tap(Key.media_volume_down)


def mute() -> None:
    _tap(Key.media_volume_mute)
