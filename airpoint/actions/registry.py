from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ParamDef:
    name: str
    label: str
    kind: str      # "str" | "state"
    default: str = ""


@dataclass
class ActionDef:
    key: str
    category: str
    label: str
    params: list[ParamDef] = field(default_factory=list)


def _a(key: str, category: str, label: str, params: list[ParamDef] | None = None) -> ActionDef:
    return ActionDef(key=key, category=category, label=label, params=params or [])


REGISTRY: dict[str, ActionDef] = {a.key: a for a in [
    # Cursor
    _a("move",         "Cursor", "Move cursor (continuous)"),
    _a("left_click",   "Cursor", "Left click"),
    _a("right_click",  "Cursor", "Right click"),
    _a("double_click", "Cursor", "Double click"),
    _a("drag_start",   "Cursor", "Drag start"),
    _a("drag_end",     "Cursor", "Drag end"),
    _a("scroll",       "Cursor", "Scroll (velocity, both directions)"),
    _a("scroll_up",    "Cursor", "Scroll up (fixed)"),
    _a("scroll_down",  "Cursor", "Scroll down (fixed)"),
    _a("stop_scroll",  "Cursor", "Stop scrolling"),
    # Media
    _a("play_pause",   "Media", "Play / Pause"),
    _a("next_track",   "Media", "Next track"),
    _a("prev_track",   "Media", "Previous track"),
    _a("volume_up",    "Media", "Volume up"),
    _a("volume_down",  "Media", "Volume down"),
    _a("mute",         "Media", "Mute"),
    # Keyboard
    _a("send_hotkey",  "Keyboard", "Send hotkey",
       [ParamDef("combo", "Key combo", "str", "ctrl+c")]),
    # System
    _a("launch_app",   "System", "Launch app",
       [ParamDef("path", "App path", "str", "")]),
    _a("set_state",    "System", "Set state",
       [ParamDef("state", "State", "state", "ARMED")]),
]}

CATEGORIES = ["Cursor", "Media", "Keyboard", "System"]

# All gestures the pose classifier can produce (used for Listen mode picker)
ALL_GESTURES = [
    "OPEN_PALM", "FIST", "POINT", "PEACE",
    "PINCH_INDEX", "PINCH_MIDDLE", "THUMBS_UP",
]
