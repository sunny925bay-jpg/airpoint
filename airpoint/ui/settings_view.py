from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel,
    QMainWindow,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from airpoint.bindings.store import BindingStore
from airpoint.config import Config
from airpoint.ui.bindings_view import BindingsView
from airpoint.ui.preview import PreviewWidget


class SettingsWindow(QMainWindow):
    def __init__(self, config: Config, store: BindingStore | None = None, parent=None) -> None:
        super().__init__(parent)
        self._config = config
        self._store = store if store is not None else BindingStore(config)
        self.setWindowTitle("AirPoint — Settings")
        self.setMinimumSize(780, 560)
        self._build_ui()

    def _build_ui(self) -> None:
        self._preview = PreviewWidget()
        self._bindings_view = BindingsView(self._store)

        camera_tab = QWidget()
        cam_layout = QVBoxLayout(camera_tab)
        cam_layout.setContentsMargins(8, 8, 8, 8)
        cam_layout.addWidget(self._preview)

        bindings_tab = QWidget()
        bind_layout = QVBoxLayout(bindings_tab)
        bind_layout.setContentsMargins(8, 8, 8, 8)
        bind_layout.addWidget(self._bindings_view)

        tabs = QTabWidget()
        tabs.addTab(bindings_tab, "Bindings")
        tabs.addTab(camera_tab, "Camera")
        tabs.addTab(_placeholder("Gestures & calibration — coming soon"), "Gestures")
        tabs.addTab(_placeholder("Profiles / app detection — coming in M7"), "Profiles")
        self.setCentralWidget(tabs)

    @property
    def preview(self) -> PreviewWidget:
        return self._preview

    def notify_pose(self, pose_name: str) -> None:
        """Forward live pose to the bindings view (for Listen mode)."""
        self._bindings_view.on_pose(pose_name)

    def closeEvent(self, event) -> None:
        event.ignore()
        self.hide()


def _placeholder(text: str) -> QWidget:
    w = QWidget()
    layout = QVBoxLayout(w)
    label = QLabel(text)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setStyleSheet("color: #9ca3af; font-size: 14px;")
    layout.addWidget(label)
    return w
