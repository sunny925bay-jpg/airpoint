from __future__ import annotations

import copy

from airpoint.bindings.model import Binding, Profile


def _b(gesture: str, action: str, **params) -> Binding:
    return Binding(gesture=gesture, action=action, params=dict(params))


DEFAULT = Profile(
    name="Default",
    match=[],
    bindings=[
        _b("POINT",        "move"),
        _b("PINCH_INDEX",  "left_click"),
        _b("PINCH_MIDDLE", "right_click"),
        _b("PEACE",        "scroll"),
        _b("THUMBS_UP",    "stop_scroll"),
    ],
)

SPOTIFY = Profile(
    name="Spotify",
    match=["Spotify.exe", "spotify"],
    bindings=[
        _b("PINCH_INDEX", "play_pause"),
        _b("PEACE",       "next_track"),
        _b("POINT",       "prev_track"),
        _b("THUMBS_UP",   "volume_up"),
    ],
)

CHROME = Profile(
    name="Chrome",
    match=["chrome.exe", "Google Chrome"],
    bindings=[
        _b("POINT",        "move"),
        _b("PINCH_INDEX",  "left_click"),
        _b("PEACE",        "scroll_up"),
        _b("PINCH_MIDDLE", "send_hotkey", combo="ctrl+tab"),
    ],
)

PRESENTATION = Profile(
    name="Presentation",
    match=["POWERPNT.EXE", "Keynote"],
    bindings=[
        _b("PEACE",     "send_hotkey", combo="Right"),
        _b("POINT",     "send_hotkey", combo="Left"),
        _b("OPEN_PALM", "send_hotkey", combo="Escape"),
    ],
)

ALL_PRESETS: list[Profile] = [DEFAULT, SPOTIFY, CHROME, PRESENTATION]
_PRESET_MAP: dict[str, Profile] = {p.name: p for p in ALL_PRESETS}


def preset_for(profile_name: str) -> Profile | None:
    return _PRESET_MAP.get(profile_name)


def fresh_copy(preset: Profile) -> Profile:
    return copy.deepcopy(preset)
