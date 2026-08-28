from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QActionGroup, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from airpoint.core.state import AppState

_STATE_COLORS: dict[AppState, str] = {
    AppState.OFF:   "#6b7280",  # gray
    AppState.ARMED: "#f59e0b",  # amber
    AppState.LIVE:  "#22c55e",  # green
}

_STATE_LABELS: dict[AppState, str] = {
    AppState.OFF:   "OFF",
    AppState.ARMED: "ARMED",
    AppState.LIVE:  "LIVE",
}


def _make_icon(color: str, size: int = 22) -> QIcon:
    pixmap = QPixmap(QSize(size, size))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(color))
    painter.setPen(Qt.PenStyle.NoPen)
    m = 2
    painter.drawEllipse(m, m, size - 2 * m, size - 2 * m)
    painter.end()
    return QIcon(pixmap)


class TrayIcon(QSystemTrayIcon):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._icons = {s: _make_icon(_STATE_COLORS[s]) for s in AppState}
        self._state = AppState.OFF
        self._open_settings_cb: Callable[[], None] | None = None
        self._quit_cb: Callable[[], None] | None = None
        self._state_change_cb: Callable[[AppState], None] | None = None
        self._profile_cb: Callable[[str | None], None] | None = None
        self._open_onboarding_cb: Callable[[], None] | None = None
        self._build_menu()
        self._sync()
        self.activated.connect(self._on_activated)

    def set_callbacks(
        self,
        open_settings: Callable[[], None] | None = None,
        quit_app: Callable[[], None] | None = None,
        on_state_change: Callable[[AppState], None] | None = None,
        on_profile_selected: Callable[[str | None], None] | None = None,
        open_onboarding: Callable[[], None] | None = None,
    ) -> None:
        self._open_settings_cb = open_settings
        self._quit_cb = quit_app
        self._state_change_cb = on_state_change
        self._profile_cb = on_profile_selected
        self._open_onboarding_cb = open_onboarding

    def set_state(self, state: AppState) -> None:
        """Update the icon + menu to reflect a state change (no callback fired)."""
        self._state = state
        self._sync()

    def set_profiles(self, profile_names: list[str], active_name: str | None) -> None:
        """Rebuild the Profile submenu with current profile list and active selection."""
        self._profile_menu.clear()

        auto_action = self._profile_menu.addAction("Auto-detect")
        auto_action.setCheckable(True)
        auto_action.setChecked(active_name is None)
        auto_action.triggered.connect(lambda: self._select_profile(None))

        if profile_names:
            self._profile_menu.addSeparator()
            group = QActionGroup(self._profile_menu)
            group.setExclusive(True)
            for name in profile_names:
                a = self._profile_menu.addAction(name)
                a.setCheckable(True)
                a.setChecked(name == active_name)
                a.triggered.connect(lambda checked, n=name: self._select_profile(n) if checked else None)
                group.addAction(a)

    def _select_profile(self, name: str | None) -> None:
        if self._profile_cb:
            self._profile_cb(name)

    def _request(self, new_state: AppState) -> None:
        """Ask the app to transition to new_state via the callback."""
        if self._state_change_cb:
            self._state_change_cb(new_state)

    def _sync(self) -> None:
        self.setIcon(self._icons[self._state])
        self.setToolTip(f"AirPoint — {_STATE_LABELS[self._state]}")
        self._state_action.setText(f"AirPoint — {_STATE_LABELS[self._state]}")

        # Arm / Disarm action
        if self._state == AppState.OFF:
            self._arm_action.setText("Arm")
            self._arm_action.setVisible(True)
        else:
            self._arm_action.setText("Disarm")
            self._arm_action.setVisible(True)

        # Go Live only visible when ARMED
        self._live_action.setVisible(self._state == AppState.ARMED)

    def _build_menu(self) -> None:
        menu = QMenu()

        self._state_action = menu.addAction("AirPoint — OFF")
        self._state_action.setEnabled(False)
        menu.addSeparator()

        self._arm_action = menu.addAction("Arm")
        self._arm_action.triggered.connect(self._toggle_arm)

        self._live_action = menu.addAction("Go Live")
        self._live_action.triggered.connect(lambda: self._request(AppState.LIVE))
        self._live_action.setVisible(False)

        menu.addSeparator()
        self._profile_menu = QMenu("Profile")
        menu.addMenu(self._profile_menu)
        menu.addSeparator()
        menu.addAction("Settings…").triggered.connect(self._open_settings)
        menu.addAction("Setup Wizard…").triggered.connect(self._open_onboarding)
        menu.addSeparator()
        menu.addAction("Quit").triggered.connect(self._quit)
        self.setContextMenu(menu)

    def _toggle_arm(self) -> None:
        if self._state == AppState.OFF:
            self._request(AppState.ARMED)
        else:
            self._request(AppState.OFF)

    def _open_settings(self) -> None:
        if self._open_settings_cb:
            self._open_settings_cb()

    def _open_onboarding(self) -> None:
        if self._open_onboarding_cb:
            self._open_onboarding_cb()

    def _quit(self) -> None:
        if self._quit_cb:
            self._quit_cb()

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._toggle_arm()
