from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QVBoxLayout, QWidget

from airpoint.ui.preview import PreviewWidget

_W = 300
_H = 225
_MARGIN = 16   # gap from screen edge


class LivePreviewWindow(QWidget):
    """Frameless floating camera preview shown only while in LIVE state.

    Always on top, never steals focus. Draggable by click-and-drag.
    """

    def __init__(self, screen_w: int, screen_h: int, parent=None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(_W, _H)

        # Default position: bottom-right corner, above taskbar
        self.move(screen_w - _W - _MARGIN, screen_h - _H - 60)

        self._preview = PreviewWidget()
        self._preview.setStyleSheet(
            "background: #0d0d0d; border: 1px solid #22c55e; border-radius: 6px;"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._preview)

        self._drag_pos = None

    # ------------------------------------------------------------------ public

    @property
    def preview(self) -> PreviewWidget:
        return self._preview

    # ------------------------------------------------------------------ drag

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_pos = None
