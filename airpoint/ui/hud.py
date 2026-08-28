from __future__ import annotations

import ctypes
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from airpoint.core.state import AppState

_RETICLE_R = 22
_GAP = 7
_ARM = 12
_TEXT_H = 20   # space above crosshair for pose label
_INNER = (_RETICLE_R + _ARM + _GAP + 4)
_W = _INNER * 2
_H = _INNER * 2 + _TEXT_H


class HUD(QWidget):
    """Always-on-top click-through overlay.

    Draws a pose label + crosshair + contracting ring at the mapped cursor position.
    """

    def __init__(self, screen_w: int, screen_h: int, parent=None) -> None:
        super().__init__(parent)
        self._screen_w = screen_w
        self._screen_h = screen_h
        self._cx = screen_w // 2
        self._cy = screen_h // 2
        self._pinch_ratio = 1.0
        self._state = AppState.OFF
        self._pose = ""

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(_W, _H)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        _make_click_through(self)

    def set_state(self, state: AppState) -> None:
        self._state = state

    def set_pose(self, pose_name: str) -> None:
        self._pose = pose_name.replace("_", " ")
        self.update()

    def update_cursor(self, x: int, y: int, pinch_ratio: float = 1.0) -> None:
        self._pinch_ratio = pinch_ratio
        # Centre the crosshair at (x, y); text area sits above it
        self.move(x - _INNER, y - _INNER - _TEXT_H)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        ring_color = QColor(255, 70, 70) if self._pinch_ratio < 0.45 else QColor(0, 220, 120)

        # Pose label above the crosshair
        if self._pose:
            font = QFont("Segoe UI", 9)
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(QPen(ring_color))
            painter.drawText(0, 0, _W, _TEXT_H, Qt.AlignmentFlag.AlignCenter, self._pose)

        cx = _INNER
        cy = _INNER + _TEXT_H

        # Ring contracts as pinch ratio drops
        ring_r = max(6, int(_RETICLE_R * self._pinch_ratio))
        pen = QPen(ring_color, 2)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(cx - ring_r, cy - ring_r, ring_r * 2, ring_r * 2)

        # Crosshair
        pen.setWidth(1)
        painter.setPen(pen)
        painter.drawLine(cx - _ARM - _GAP, cy, cx - _GAP, cy)
        painter.drawLine(cx + _GAP, cy, cx + _ARM + _GAP, cy)
        painter.drawLine(cx, cy - _ARM - _GAP, cx, cy - _GAP)
        painter.drawLine(cx, cy + _GAP, cx, cy + _ARM + _GAP)

        painter.end()


def _make_click_through(widget: QWidget) -> None:
    if sys.platform != "win32":
        return
    try:
        hwnd = int(widget.winId())
        GWL_EXSTYLE = -20
        style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        ctypes.windll.user32.SetWindowLongW(
            hwnd, GWL_EXSTYLE, style | 0x00080000 | 0x00000020
        )
    except Exception:
        pass
