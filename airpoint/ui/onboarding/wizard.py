from __future__ import annotations

import time

import cv2
from PySide6.QtCore import QThread, Qt, Signal, QTimer
from PySide6.QtGui import QFont, QImage, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from airpoint.config import Settings
from airpoint.core.capture import Camera
from airpoint.core.landmarks import FrameResult, LandmarkDetector
from airpoint.core.pose import PoseClassifier

# ------------------------------------------------------------------ practice gestures

_PRACTICE = [
    (
        "POINT",
        "Point",
        "Extend your index finger.\nThis moves the cursor.",
    ),
    (
        "PINCH_INDEX",
        "Index Pinch",
        "Pinch thumb and index finger together.\nThis clicks.",
    ),
    (
        "PEACE",
        "Peace Sign",
        "Extend index and middle fingers.\nThis scrolls up.",
    ),
    (
        "FIST",
        "Fist",
        "Close all fingers into a fist.\nThis disengages AirPoint.",
    ),
]

_HOLD_FRAMES = 25   # consecutive matching frames to pass
_CAMERA_W    = 400
_CAMERA_H    = 300


# ------------------------------------------------------------------ camera worker

class _CameraWorker(QThread):
    """Minimal camera → MediaPipe thread for onboarding only."""

    frame_ready  = Signal(object)   # ndarray BGR
    pose_changed = Signal(str)      # Pose.name string

    def __init__(self, camera_index: int, parent=None) -> None:
        super().__init__(parent)
        self._index = camera_index
        self._stop  = False
        self._latest_result: FrameResult | None = None

    def run(self) -> None:
        camera = Camera(index=self._index, fps=30)
        if not camera.open():
            return
        camera._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        detector   = LandmarkDetector(on_result=self._on_result)
        classifier = PoseClassifier()
        start      = time.monotonic()
        prev_pose  = ""

        try:
            while not self._stop:
                ok, frame = camera.read()
                if not ok or frame is None:
                    self.msleep(30)
                    continue

                ts_ms = int((time.monotonic() - start) * 1000)
                detector.push_frame(frame, ts_ms)
                self.frame_ready.emit(frame)

                result = self._latest_result or FrameResult()
                if result.hands:
                    new_pose = classifier.update(result.hands[0].landmarks)
                    if new_pose is not None and new_pose.name != prev_pose:
                        prev_pose = new_pose.name
                        self.pose_changed.emit(new_pose.name)
                else:
                    classifier.update([])
                    if prev_pose != "":
                        prev_pose = ""
                        self.pose_changed.emit("UNKNOWN")
        finally:
            detector.close()
            camera.release()

    def stop(self) -> None:
        self._stop = True
        self.wait(2000)

    def _on_result(self, result: FrameResult) -> None:
        self._latest_result = result


# ------------------------------------------------------------------ step widgets

class _WelcomeStep(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(16)

        title = QLabel("Welcome to AirPoint")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        f = QFont()
        f.setPointSize(22)
        f.setBold(True)
        title.setFont(f)

        sub = QLabel(
            "Control your computer with hand gestures.\n\n"
            "This short setup will verify your camera\n"
            "and walk you through the basic gestures."
        )
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setWordWrap(True)
        fs = QFont()
        fs.setPointSize(12)
        sub.setFont(fs)
        sub.setStyleSheet("color: #9ca3af;")

        layout.addStretch()
        layout.addWidget(title)
        layout.addSpacing(8)
        layout.addWidget(sub)
        layout.addStretch()


class _CameraStep(QWidget):
    camera_ok = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._got_frame = False

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(12)

        title = QLabel("Camera Check")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        f = QFont(); f.setPointSize(18); f.setBold(True)
        title.setFont(f)

        self._preview = QLabel()
        self._preview.setFixedSize(_CAMERA_W, _CAMERA_H)
        self._preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview.setStyleSheet("background:#111; border-radius:6px;")
        self._preview.setText("Waiting for camera…")

        self._status = QLabel("Starting camera…")
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status.setStyleSheet("color: #9ca3af;")

        layout.addStretch()
        layout.addWidget(title)
        layout.addSpacing(8)
        layout.addWidget(self._preview, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._status)
        layout.addStretch()

    def on_frame(self, frame) -> None:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        img = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888)
        pix = QPixmap.fromImage(img).scaled(
            _CAMERA_W, _CAMERA_H,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._preview.setPixmap(pix)
        if not self._got_frame:
            self._got_frame = True
            self._status.setText("Camera ready!")
            self._status.setStyleSheet("color: #22c55e;")
            self.camera_ok.emit()


class _PracticeStep(QWidget):
    all_done = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._step_index   = 0
        self._hold_count   = 0
        self._current_pose = ""

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(10)

        title = QLabel("Learn the Gestures")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        f = QFont(); f.setPointSize(18); f.setBold(True)
        title.setFont(f)

        self._counter = QLabel()
        self._counter.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._counter.setStyleSheet("color: #9ca3af; font-size: 12px;")

        self._gesture_name = QLabel()
        self._gesture_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        fg = QFont(); fg.setPointSize(16); fg.setBold(True)
        self._gesture_name.setFont(fg)

        self._gesture_desc = QLabel()
        self._gesture_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._gesture_desc.setWordWrap(True)
        self._gesture_desc.setStyleSheet("color: #9ca3af;")

        self._preview = QLabel()
        self._preview.setFixedSize(_CAMERA_W, _CAMERA_H)
        self._preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview.setStyleSheet("background:#111; border-radius:6px;")

        self._progress = QProgressBar()
        self._progress.setRange(0, _HOLD_FRAMES)
        self._progress.setValue(0)
        self._progress.setFixedWidth(_CAMERA_W)
        self._progress.setTextVisible(False)
        self._progress.setFixedHeight(8)

        self._hint = QLabel("Make the gesture above and hold it.")
        self._hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._hint.setStyleSheet("color: #6b7280; font-size: 11px;")

        layout.addStretch()
        layout.addWidget(title)
        layout.addWidget(self._counter)
        layout.addSpacing(4)
        layout.addWidget(self._gesture_name)
        layout.addWidget(self._gesture_desc)
        layout.addSpacing(8)
        layout.addWidget(self._preview, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._progress, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._hint)
        layout.addStretch()

        self._refresh_ui()

    def reset(self) -> None:
        self._step_index = 0
        self._hold_count = 0
        self._current_pose = ""
        self._progress.setValue(0)
        self._refresh_ui()

    def on_frame(self, frame) -> None:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        img = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888)
        pix = QPixmap.fromImage(img).scaled(
            _CAMERA_W, _CAMERA_H,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._preview.setPixmap(pix)

    def on_pose(self, pose_name: str) -> None:
        if self._step_index >= len(_PRACTICE):
            return
        target = _PRACTICE[self._step_index][0]
        if pose_name == target:
            self._hold_count += 1
            self._progress.setValue(self._hold_count)
            if self._hold_count >= _HOLD_FRAMES:
                self._advance()
        else:
            self._hold_count = 0
            self._progress.setValue(0)

    def skip_current(self) -> None:
        self._advance()

    def _advance(self) -> None:
        self._step_index += 1
        self._hold_count  = 0
        self._progress.setValue(0)
        if self._step_index >= len(_PRACTICE):
            self.all_done.emit()
        else:
            self._refresh_ui()

    def _refresh_ui(self) -> None:
        if self._step_index >= len(_PRACTICE):
            return
        _, name, desc = _PRACTICE[self._step_index]
        total = len(_PRACTICE)
        self._counter.setText(f"Gesture {self._step_index + 1} of {total}")
        self._gesture_name.setText(name)
        self._gesture_desc.setText(desc)


class _DoneStep(QWidget):
    arm_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(16)

        title = QLabel("You're all set!")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        f = QFont(); f.setPointSize(22); f.setBold(True)
        title.setFont(f)

        sub = QLabel(
            "Default gesture bindings:\n\n"
            "  POINT         →  Move cursor\n"
            "  Index Pinch   →  Left click\n"
            "  Middle Pinch  →  Right click\n"
            "  Peace Sign    →  Scroll up\n"
            "  Fist          →  Disengage\n\n"
            "You can customise these anytime in Settings → Bindings."
        )
        sub.setAlignment(Qt.AlignmentFlag.AlignLeft)
        fs = QFont(); fs.setPointSize(11)
        sub.setFont(fs)
        sub.setStyleSheet("color: #9ca3af;")

        arm_btn = QPushButton("Arm AirPoint")
        arm_btn.setFixedWidth(200)
        arm_btn.clicked.connect(self.arm_requested)

        layout.addStretch()
        layout.addWidget(title)
        layout.addSpacing(8)
        layout.addWidget(sub, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(16)
        layout.addWidget(arm_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()


# ------------------------------------------------------------------ wizard

_STEP_WELCOME  = 0
_STEP_CAMERA   = 1
_STEP_PRACTICE = 2
_STEP_DONE     = 3


class OnboardingWizard(QDialog):
    arm_requested = Signal()

    def __init__(self, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._worker: _CameraWorker | None = None
        self._camera_confirmed = False

        self.setWindowTitle("AirPoint Setup")
        self.setMinimumSize(560, 520)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)

        # Steps
        self._welcome  = _WelcomeStep()
        self._camera   = _CameraStep()
        self._practice = _PracticeStep()
        self._done     = _DoneStep()

        self._camera.camera_ok.connect(self._on_camera_ok)
        self._practice.all_done.connect(self._on_practice_done)
        self._done.arm_requested.connect(self._on_arm)

        self._stack = QStackedWidget()
        self._stack.addWidget(self._welcome)
        self._stack.addWidget(self._camera)
        self._stack.addWidget(self._practice)
        self._stack.addWidget(self._done)

        # Nav bar
        self._back_btn = QPushButton("← Back")
        self._back_btn.clicked.connect(self._go_back)

        self._next_btn = QPushButton("Next →")
        self._next_btn.setDefault(True)
        self._next_btn.clicked.connect(self._go_next)

        self._skip_btn = QPushButton("Skip gesture")
        self._skip_btn.setVisible(False)
        self._skip_btn.clicked.connect(self._on_skip)

        self._close_btn = QPushButton("Close")
        self._close_btn.setVisible(False)
        self._close_btn.clicked.connect(self.accept)

        nav = QHBoxLayout()
        nav.addWidget(self._back_btn)
        nav.addStretch()
        nav.addWidget(self._skip_btn)
        nav.addWidget(self._next_btn)
        nav.addWidget(self._close_btn)

        root = QVBoxLayout(self)
        root.addWidget(self._stack)
        root.addLayout(nav)

        self._go_to(_STEP_WELCOME)

    # ------------------------------------------------------------------ navigation

    def _go_to(self, index: int) -> None:
        prev = self._stack.currentIndex()
        self._stack.setCurrentIndex(index)

        # Camera worker lifecycle
        if index == _STEP_CAMERA or index == _STEP_PRACTICE:
            self._ensure_worker()
        elif prev in (_STEP_CAMERA, _STEP_PRACTICE) and index not in (_STEP_CAMERA, _STEP_PRACTICE):
            self._stop_worker()

        # Connect worker signals to the right step widget
        if self._worker is not None:
            try:
                self._worker.frame_ready.disconnect()
                self._worker.pose_changed.disconnect()
            except RuntimeError:
                pass
            if index == _STEP_CAMERA:
                self._worker.frame_ready.connect(self._camera.on_frame, Qt.ConnectionType.QueuedConnection)
            elif index == _STEP_PRACTICE:
                self._worker.frame_ready.connect(self._practice.on_frame, Qt.ConnectionType.QueuedConnection)
                self._worker.pose_changed.connect(self._practice.on_pose, Qt.ConnectionType.QueuedConnection)

        # Button visibility
        self._back_btn.setVisible(index > _STEP_WELCOME)
        self._skip_btn.setVisible(index == _STEP_PRACTICE)
        self._next_btn.setVisible(index < _STEP_DONE)
        self._close_btn.setVisible(index == _STEP_DONE)

        # Next button state
        if index == _STEP_CAMERA:
            self._next_btn.setEnabled(self._camera_confirmed)
        else:
            self._next_btn.setEnabled(True)

    def _go_next(self) -> None:
        cur = self._stack.currentIndex()
        if cur < _STEP_DONE:
            if cur == _STEP_PRACTICE:
                self._go_to(_STEP_DONE)
            else:
                self._go_to(cur + 1)

    def _go_back(self) -> None:
        cur = self._stack.currentIndex()
        if cur > _STEP_WELCOME:
            self._go_to(cur - 1)

    def _on_skip(self) -> None:
        self._practice.skip_current()

    # ------------------------------------------------------------------ signals

    def _on_camera_ok(self) -> None:
        self._camera_confirmed = True
        self._next_btn.setEnabled(True)

    def _on_practice_done(self) -> None:
        self._go_to(_STEP_DONE)

    def _on_arm(self) -> None:
        self.arm_requested.emit()
        self.accept()

    # ------------------------------------------------------------------ worker

    def _ensure_worker(self) -> None:
        if self._worker is not None:
            return
        self._worker = _CameraWorker(camera_index=self._settings.camera_index)
        self._worker.start()

    def _stop_worker(self) -> None:
        if self._worker is None:
            return
        try:
            self._worker.frame_ready.disconnect()
            self._worker.pose_changed.disconnect()
        except RuntimeError:
            pass
        self._worker.stop()
        self._worker = None

    def closeEvent(self, event) -> None:
        self._stop_worker()
        super().closeEvent(event)

    def reject(self) -> None:
        self._stop_worker()
        super().reject()
