from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Qt, Signal
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from airpoint.actions.dispatch import ActionDispatcher
from airpoint.bindings.resolver import ProfileResolver
from airpoint.bindings.store import BindingStore
from airpoint.config import Config
from airpoint.core.engine import VisionWorker
from airpoint.core.hotkey import GlobalHotkey
from airpoint.core.injector import CursorInjector
from airpoint.core.state import AppState, StateMachine
from airpoint.resources import resource_path
from airpoint.ui.hud import HUD
from airpoint.ui.live_preview import LivePreviewWindow
from airpoint.ui.onboarding import OnboardingWizard
from airpoint.ui.settings_view import SettingsWindow
from airpoint.ui.tray import TrayIcon

_PROFILE_POLL_MS = 500


class _Bridge(QObject):
    """Thin QObject so pynput's thread can safely signal the Qt main thread."""
    kill_requested = Signal()


class Application:
    def __init__(self, qt_app: QApplication) -> None:
        self._qt = qt_app
        self._config = Config.load()
        self._store = BindingStore(self._config)  # seeds default profile on first run
        self._resolver = ProfileResolver(self._config)
        self._active_profile_name: str | None = None  # None = auto-detect
        self._worker: VisionWorker | None = None
        self._settings_window: SettingsWindow | None = None

        _apply_theme(qt_app)

        screen = qt_app.primaryScreen().size()
        self._screen_w = screen.width()
        self._screen_h = screen.height()

        self._hud = HUD(self._screen_w, self._screen_h)
        self._live_preview = LivePreviewWindow(self._screen_w, self._screen_h)
        self._injector = CursorInjector()
        self._dispatcher = ActionDispatcher(self._injector)

        # Bridge for cross-thread kill signal (pynput → Qt main thread)
        self._bridge = _Bridge()
        self._bridge.kill_requested.connect(self._do_kill, Qt.ConnectionType.QueuedConnection)

        if not QSystemTrayIcon.isSystemTrayAvailable():
            raise RuntimeError("No system tray detected.")

        self._tray = TrayIcon()
        self._tray.set_callbacks(
            open_settings=self._show_settings,
            quit_app=self._quit,
            on_state_change=self._tray_requested,
            on_profile_selected=self._on_profile_override,
            open_onboarding=self._show_onboarding,
        )
        self._tray.show()
        self._refresh_tray_profiles()

        self._profile_timer = QTimer()
        self._profile_timer.setInterval(_PROFILE_POLL_MS)
        self._profile_timer.timeout.connect(self._poll_profile)

        self._sm = StateMachine(on_change=self._on_state_change)
        self._dispatcher.set_state_machine(self._sm)
        self._dispatcher.set_profile(self._config.default_profile)

        if not self._config.settings.has_seen_onboarding:
            QTimer.singleShot(500, self._show_onboarding)

        self._hotkey = GlobalHotkey(
            self._config.settings.kill_hotkey,
            callback=self._bridge.kill_requested.emit,  # safe from any thread
        )
        self._hotkey.start()

    # ------------------------------------------------------------------ state

    def _tray_requested(self, new_state: AppState) -> None:
        self._sm.transition(new_state)

    def _do_kill(self) -> None:
        """Runs on the Qt main thread via the queued bridge signal."""
        self._sm.kill()

    def _on_state_change(self, state: AppState) -> None:
        self._tray.set_state(state)
        self._hud.set_state(state)

        if state == AppState.OFF:
            self._profile_timer.stop()
            self._dispatcher.stop()
            self._stop_worker()
            self._hud.hide()
            self._live_preview.hide()

        elif state == AppState.ARMED:
            self._profile_timer.stop()
            self._dispatcher.stop()
            self._start_worker()
            self._live_preview.hide()
            if self._config.settings.show_hud:
                self._hud.show()

        elif state == AppState.LIVE:
            self._poll_profile()
            self._profile_timer.start()
            self._live_preview.show()
            if self._config.settings.show_hud:
                self._hud.show()

    # ------------------------------------------------------------------ worker

    def _start_worker(self) -> None:
        if self._worker is not None:
            return
        self._worker = VisionWorker(self._config.settings, self._screen_w, self._screen_h)
        self._worker.error.connect(self._on_worker_error)
        self._worker.cursor_moved.connect(self._on_cursor_moved, Qt.ConnectionType.QueuedConnection)
        self._worker.pinch_detected.connect(self._on_pinch, Qt.ConnectionType.QueuedConnection)
        self._worker.pose_changed.connect(self._on_pose_changed, Qt.ConnectionType.QueuedConnection)
        self._worker.engage_requested.connect(self._on_engage, Qt.ConnectionType.QueuedConnection)
        self._worker.disengage_requested.connect(self._on_disengage, Qt.ConnectionType.QueuedConnection)
        self._worker.hand_lost.connect(self._on_hand_lost, Qt.ConnectionType.QueuedConnection)
        self._worker.frame_ready.connect(
            self._live_preview.preview.update_frame, Qt.ConnectionType.QueuedConnection
        )
        if self._settings_window is not None:
            self._connect_worker_to_preview()
        self._worker.start()

    def _stop_worker(self) -> None:
        if self._worker is None:
            return
        self._worker.stop()
        self._worker = None
        if self._settings_window is not None:
            self._settings_window.preview.clear()

    def _connect_worker_to_preview(self) -> None:
        assert self._worker is not None
        assert self._settings_window is not None
        self._worker.frame_ready.connect(
            self._settings_window.preview.update_frame,
            Qt.ConnectionType.QueuedConnection,
        )

    # ------------------------------------------------------------------ events

    def _on_cursor_moved(self, x: int, y: int) -> None:
        self._hud.update_cursor(x, y)
        if self._sm.state == AppState.LIVE:
            self._dispatcher.on_cursor_moved(x, y)

    def _on_pinch(self, gesture: str, x: int, y: int) -> None:
        if self._sm.state == AppState.LIVE:
            self._dispatcher.on_pinch(gesture, x, y)

    def _on_pose_changed(self, pose_name: str) -> None:
        self._hud.set_pose(pose_name)
        self._live_preview.preview.set_pose(pose_name)
        if self._settings_window is not None:
            self._settings_window.preview.set_pose(pose_name)
            self._settings_window.notify_pose(pose_name)
        if self._sm.state == AppState.LIVE:
            self._dispatcher.on_pose_changed(pose_name)

    # ------------------------------------------------------------------ profiles

    def _poll_profile(self) -> None:
        profile = self._resolver.resolve()
        self._dispatcher.set_profile(profile)

    def _on_profile_override(self, name: str | None) -> None:
        if name is None:
            self._resolver.set_override(None)
        else:
            profile = self._store.profile_by_name(name)
            self._resolver.set_override(profile)
        self._active_profile_name = name
        self._refresh_tray_profiles()
        if self._sm.state == AppState.LIVE:
            self._poll_profile()

    def _refresh_tray_profiles(self) -> None:
        names = [p.name for p in self._store.all_profiles]
        self._tray.set_profiles(names, self._active_profile_name)

    def _on_engage(self) -> None:
        self._sm.transition(AppState.LIVE)

    def _on_disengage(self) -> None:
        self._sm.transition(AppState.ARMED)

    def _on_hand_lost(self) -> None:
        self._sm.transition(AppState.ARMED)

    def _on_worker_error(self, msg: str) -> None:
        print(f"[AirPoint] Camera error: {msg}")
        self._sm.kill()

    # ------------------------------------------------------------------ ui

    def _show_settings(self) -> None:
        if self._settings_window is None:
            self._settings_window = SettingsWindow(self._config, store=self._store)
            if self._worker is not None:
                self._connect_worker_to_preview()
        self._settings_window.show()
        self._settings_window.raise_()
        self._settings_window.activateWindow()

    def _show_onboarding(self) -> None:
        wizard = OnboardingWizard(self._config.settings)
        wizard.arm_requested.connect(lambda: self._sm.transition(AppState.ARMED))
        wizard.exec()
        self._config.settings.has_seen_onboarding = True
        self._config.save()

    def _quit(self) -> None:
        self._hotkey.stop()
        self._stop_worker()
        self._config.save()
        self._qt.quit()

    def run(self) -> int:
        return self._qt.exec()


def _apply_theme(app: QApplication) -> None:
    qss_path = resource_path("ui/theme.qss")
    if qss_path.exists():
        app.setStyleSheet(qss_path.read_text(encoding="utf-8"))
