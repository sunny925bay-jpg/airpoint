from __future__ import annotations

from PySide6.QtCore import QObject, QTimer

from airpoint.bindings.model import Binding, Profile
from airpoint.core.injector import CursorInjector

_SCROLL_INTERVAL_MS = 40     # tick rate for scroll (ms)
_SCROLL_AMOUNT      = 3      # fixed scroll units for scroll_up / scroll_down
_VEL_ALPHA          = 0.35   # EMA weight for scroll velocity smoothing
_VEL_SCALE          = 0.12   # pixel-delta → scroll units per tick
_VEL_DEAD_ZONE      = 2      # pixel deltas smaller than this are ignored
_VEL_MAX            = 18     # maximum scroll units per tick
_VEL_DECAY          = 0.65   # velocity decay factor when hand is still


class ActionDispatcher(QObject):
    """Routes gesture events to OS actions via the active profile's bindings."""

    def __init__(self, injector: CursorInjector, parent=None) -> None:
        super().__init__(parent)
        self._injector  = injector
        self._profile: Profile | None = None
        self._sm        = None
        self._pose      = ""

        self._scroll_timer = QTimer(self)
        self._scroll_timer.timeout.connect(self._scroll_tick)
        self._scroll_dy   = 0
        self._scroll_vel  = 0.0   # smoothed vertical velocity (px/frame)
        self._scroll_auto = False  # True when using velocity-based scroll

        self._last_y = 0

    def set_profile(self, profile: Profile) -> None:
        self._profile = profile

    def set_state_machine(self, sm) -> None:
        self._sm = sm

    def stop(self) -> None:
        self._scroll_timer.stop()
        self._scroll_dy   = 0
        self._scroll_vel  = 0.0
        self._scroll_auto = False
        self._pose        = ""

    # ------------------------------------------------------------------ slots

    def on_cursor_moved(self, x: int, y: int) -> None:
        if self._scroll_auto:
            delta_y = self._last_y - y  # positive = hand moved up = scroll up
            if abs(delta_y) >= _VEL_DEAD_ZONE:
                self._scroll_vel = _VEL_ALPHA * delta_y + (1 - _VEL_ALPHA) * self._scroll_vel
            else:
                self._scroll_vel *= _VEL_DECAY
            raw = self._scroll_vel * _VEL_SCALE
            self._scroll_dy = max(-_VEL_MAX, min(_VEL_MAX, round(raw)))

        self._last_y = y
        self._injector.move(x, y)  # always track — no pose gate

    def on_pose_changed(self, pose_name: str) -> None:
        prev      = self._pose
        self._pose = pose_name

        if self._scroll_timer.isActive() or self._scroll_auto:
            prev_b = self._find(prev)
            if prev_b and prev_b.action in ("scroll", "scroll_up", "scroll_down"):
                self._scroll_timer.stop()
                self._scroll_dy   = 0
                self._scroll_vel  = 0.0
                self._scroll_auto = False

        b = self._find(pose_name)
        if b:
            self._execute(b.action, b.params)

    def on_pinch(self, gesture: str, x: int, y: int) -> None:
        b = self._find(gesture)
        if b:
            self._execute(b.action, b.params, x=x, y=y, has_position=True)

    # ------------------------------------------------------------------ dispatch

    def _execute(
        self,
        action: str,
        params: dict,
        x: int = 0,
        y: int = 0,
        has_position: bool = False,
    ) -> None:
        from airpoint.actions import cursor, media
        from airpoint.actions.keyboard import send_hotkey
        from airpoint.actions.system import launch_app, set_state

        match action:
            case "move":
                pass
            case "left_click":
                self._injector.left_click(x, y) if has_position else self._injector.left_click()
            case "right_click":
                self._injector.right_click(x, y) if has_position else self._injector.right_click()
            case "double_click":
                cursor.double_click()
            case "drag_start":
                cursor.drag_start()
            case "drag_end":
                cursor.drag_end()
            case "scroll":
                self._scroll_auto = True
                self._scroll_vel  = 0.0
                self._scroll_dy   = 0
                self._scroll_timer.start(_SCROLL_INTERVAL_MS)
            case "scroll_up":
                self._scroll_auto = False
                self._scroll_dy   = _SCROLL_AMOUNT
                self._scroll_timer.start(_SCROLL_INTERVAL_MS)
            case "scroll_down":
                self._scroll_auto = False
                self._scroll_dy   = -_SCROLL_AMOUNT
                self._scroll_timer.start(_SCROLL_INTERVAL_MS)
            case "stop_scroll":
                self._scroll_timer.stop()
                self._scroll_dy   = 0
                self._scroll_vel  = 0.0
                self._scroll_auto = False
            case "play_pause":
                media.play_pause()
            case "next_track":
                media.next_track()
            case "prev_track":
                media.prev_track()
            case "volume_up":
                media.volume_up()
            case "volume_down":
                media.volume_down()
            case "mute":
                media.mute()
            case "send_hotkey":
                send_hotkey(params.get("combo", ""))
            case "launch_app":
                launch_app(params.get("path", ""))
            case "set_state":
                set_state(params.get("state", "ARMED"), self._sm)

    def _scroll_tick(self) -> None:
        if self._scroll_dy != 0:
            from airpoint.actions.cursor import scroll
            scroll(self._scroll_dy)

    # ------------------------------------------------------------------ helpers

    def _find(self, gesture: str) -> Binding | None:
        if not self._profile or not gesture:
            return None
        return next(
            (b for b in self._profile.bindings if b.gesture == gesture and b.enabled),
            None,
        )
