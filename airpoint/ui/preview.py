from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QLabel, QSizePolicy

from airpoint.core.landmarks import FrameResult, LandmarkPoint

_CONNECTIONS: list[tuple[int, int]] = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (0, 9), (9, 10), (10, 11), (11, 12),
    (0, 13), (13, 14), (14, 15), (15, 16),
    (0, 17), (17, 18), (18, 19), (19, 20),
    (5, 9), (9, 13), (13, 17),
]

_BONE_COLOR  = QColor(0, 200, 100)
_JOINT_COLOR = QColor(255, 255, 255)
_TIP_COLOR   = QColor(255, 80, 80)
_TIPS = {4, 8, 12, 16, 20}


class PreviewWidget(QLabel):
    """Camera feed with hand skeleton and pose name overlaid."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(320, 240)
        self.setStyleSheet("background: #000;")
        self.setText("Camera not running")
        self._pose_text = ""

    def clear(self) -> None:
        self.setPixmap(QPixmap())
        self.setText("Camera not running")
        self._pose_text = ""

    def set_pose(self, pose_name: str) -> None:
        self._pose_text = pose_name.replace("_", " ")

    def update_frame(self, frame_bgr: np.ndarray, result: FrameResult) -> None:
        h, w = frame_bgr.shape[:2]
        rgb = frame_bgr[:, :, ::-1].copy()
        qimage = QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888)
        pixmap = QPixmap.fromImage(qimage)

        if result.hands:
            self._draw_skeleton(pixmap, result.hands[0].landmarks, w, h)

        self._draw_pose_label(pixmap, w, h)

        self.setPixmap(
            pixmap.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def _draw_skeleton(self, pixmap: QPixmap, landmarks: list[LandmarkPoint], w: int, h: int) -> None:
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pts = [(int(lm.x * w), int(lm.y * h)) for lm in landmarks]

        pen = QPen(_BONE_COLOR, 2)
        painter.setPen(pen)
        for a, b in _CONNECTIONS:
            if a < len(pts) and b < len(pts):
                painter.drawLine(*pts[a], *pts[b])

        for i, (x, y) in enumerate(pts):
            color = _TIP_COLOR if i in _TIPS else _JOINT_COLOR
            painter.setBrush(color)
            painter.setPen(Qt.PenStyle.NoPen)
            r = 5 if i in _TIPS else 3
            painter.drawEllipse(x - r, y - r, 2 * r, 2 * r)

        painter.end()

    def _draw_pose_label(self, pixmap: QPixmap, w: int, h: int) -> None:
        if not self._pose_text:
            return
        painter = QPainter(pixmap)
        font = QFont("Segoe UI", 14)
        font.setBold(True)
        painter.setFont(font)
        margin = 10
        # Shadow
        painter.setPen(QColor(0, 0, 0, 180))
        painter.drawText(margin + 1, margin + 1, w - margin, 30, Qt.AlignmentFlag.AlignLeft, self._pose_text)
        # Text
        painter.setPen(QColor(0, 220, 120))
        painter.drawText(margin, margin, w - margin, 30, Qt.AlignmentFlag.AlignLeft, self._pose_text)
        painter.end()
