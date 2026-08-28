from __future__ import annotations

import threading
import time

import cv2
from PySide6.QtCore import QThread, Signal

from airpoint.config import Settings
from airpoint.core.capture import Camera
from airpoint.core.filters import OneEuroFilter
from airpoint.core.geometry import dist, hand_scale
from airpoint.core.landmarks import FrameResult, LandmarkDetector
from airpoint.core.mapper import Mapper
from airpoint.core.pose import Pose, PoseClassifier

_STOP_TIMEOUT_MS = 2000
_THUMB_TIP   = 4
_INDEX_TIP   = 8
_MIDDLE_TIP  = 12
_AUTO_DISENGAGE_MS = 1500

# Velocity gate: suppress pinch when hand is moving faster than this
# (normalized landmark units per frame — ~0.015 ≈ 45 cm/s at arm's length)
_CLICK_VEL_GATE  = 0.015
_CLICK_VEL_ALPHA = 0.4    # EMA weight for velocity smoothing


class _PinchDetector:
    """Fast hysteresis + debounce + cooldown for click timing.

    Intentionally separate from PoseClassifier — clicks need precise
    timing, pose display just needs stability.
    """

    ENGAGE = 0.32
    RELEASE = 0.48
    DEBOUNCE_FRAMES = 2
    COOLDOWN_S = 0.25

    def __init__(self) -> None:
        self._pinched = False
        self._frames_below = 0
        self._last_fire = 0.0

    def reset_debounce(self) -> None:
        """Clear in-progress debounce without resetting the pinched state."""
        self._frames_below = 0

    def update(self, ratio: float) -> bool:
        now = time.monotonic()
        if not self._pinched:
            if ratio < self.ENGAGE:
                self._frames_below += 1
                if self._frames_below >= self.DEBOUNCE_FRAMES:
                    if now - self._last_fire >= self.COOLDOWN_S:
                        self._pinched = True
                        self._last_fire = now
                        return True
            else:
                self._frames_below = 0
        else:
            if ratio > self.RELEASE:
                self._pinched = False
                self._frames_below = 0
        return False


class VisionWorker(QThread):
    """Camera → MediaPipe → filter → mapper → pose → signals. No Qt widgets touched here."""

    frame_ready       = Signal(object, object)  # (frame_bgr, FrameResult)
    cursor_moved      = Signal(int, int)         # screen (x, y)
    pinch_detected    = Signal(str, int, int)     # gesture name, lag-compensated (x, y)
    pose_changed      = Signal(str)              # Pose.name string
    engage_requested  = Signal()                 # OPEN_PALM held 600 ms
    disengage_requested = Signal()              # FIST confirmed
    hand_lost         = Signal()                 # no hand for 1.5 s
    error             = Signal(str)

    def __init__(self, settings: Settings, screen_w: int, screen_h: int, parent=None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._screen_w = screen_w
        self._screen_h = screen_h
        self._stop_event = threading.Event()
        self._latest_result: FrameResult | None = None

    def run(self) -> None:
        self._stop_event.clear()

        camera = Camera(index=self._settings.camera_index, fps=self._settings.target_fps)
        if not camera.open():
            self.error.emit(f"Could not open camera index {self._settings.camera_index}.")
            return
        camera._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        detector   = LandmarkDetector(on_result=self._on_result)
        mapper     = Mapper(self._settings, self._screen_w, self._screen_h)
        filter_x   = OneEuroFilter(self._settings.smoothing_min_cutoff, self._settings.smoothing_beta)
        filter_y   = OneEuroFilter(self._settings.smoothing_min_cutoff, self._settings.smoothing_beta)
        pinch_idx  = _PinchDetector()   # PINCH_INDEX  (L4–L8)
        pinch_mid  = _PinchDetector()   # PINCH_MIDDLE (L4–L12)
        classifier = PoseClassifier(self._settings.pinch_engage_ratio)

        frame_interval = 1.0 / max(self._settings.target_fps, 1)
        start_time = time.monotonic()
        last_hand_ms: int = 0
        hand_lost_fired = False
        engage_fired = False
        prev_tip_x = 0.0
        prev_tip_y = 0.0
        click_vel  = 0.0   # smoothed tip speed (normalized units/frame)

        try:
            while not self._stop_event.is_set():
                t0 = time.monotonic()
                ok, frame = camera.read()
                if not ok or frame is None:
                    self._stop_event.wait(frame_interval)
                    continue

                now = time.monotonic()
                ts_ms = int((now - start_time) * 1000)
                detector.push_frame(frame, ts_ms)

                result = self._latest_result or FrameResult()
                self.frame_ready.emit(frame, result)

                if result.hands:
                    last_hand_ms = ts_ms
                    hand_lost_fired = False
                    lms = result.hands[0].landmarks

                    # Pose classification
                    new_pose = classifier.update(lms)
                    if new_pose is not None:
                        self.pose_changed.emit(new_pose.name)
                        engage_fired = False  # reset engage latch on any pose change
                        if new_pose == Pose.FIST:
                            self.disengage_requested.emit()

                    # Engage: OPEN_PALM held 600 ms
                    if not engage_fired and classifier.engage_ready():
                        engage_fired = True
                        self.engage_requested.emit()

                    if len(lms) > _INDEX_TIP:
                        tip = lms[_INDEX_TIP]
                        t = now - start_time
                        fx = filter_x.filter(tip.x, t)
                        fy = filter_y.filter(tip.y, t)
                        sx, sy = mapper.map(fx, fy, ts_ms)
                        self.cursor_moved.emit(sx, sy)

                        # Velocity gate: EMA of tip displacement per frame
                        raw_vel = ((tip.x - prev_tip_x) ** 2 + (tip.y - prev_tip_y) ** 2) ** 0.5
                        click_vel = _CLICK_VEL_ALPHA * raw_vel + (1 - _CLICK_VEL_ALPHA) * click_vel
                        prev_tip_x, prev_tip_y = tip.x, tip.y
                        hand_moving = click_vel > _CLICK_VEL_GATE

                        scale = hand_scale(lms)
                        if scale > 1e-6:
                            lag = mapper.history.at_lag(ts_ms, lag_ms=120)
                            cx = lag.x if lag else sx
                            cy = lag.y if lag else sy

                            if hand_moving:
                                # Reset debounce so motion can't accumulate toward a click
                                pinch_idx.reset_debounce()
                                pinch_mid.reset_debounce()
                            else:
                                idx_ratio = dist(lms[_THUMB_TIP], lms[_INDEX_TIP]) / scale
                                if pinch_idx.update(idx_ratio):
                                    self.pinch_detected.emit("PINCH_INDEX", cx, cy)

                                mid_ratio = dist(lms[_THUMB_TIP], lms[_MIDDLE_TIP]) / scale
                                if pinch_mid.update(mid_ratio):
                                    self.pinch_detected.emit("PINCH_MIDDLE", cx, cy)
                else:
                    if not hand_lost_fired and last_hand_ms > 0:
                        if ts_ms - last_hand_ms >= _AUTO_DISENGAGE_MS:
                            hand_lost_fired = True
                            engage_fired = False
                            self.hand_lost.emit()

                elapsed = time.monotonic() - t0
                wait = frame_interval - elapsed
                if wait > 0:
                    self._stop_event.wait(wait)
        finally:
            detector.close()
            camera.release()

    def stop(self) -> None:
        self._stop_event.set()
        self.wait(_STOP_TIMEOUT_MS)

    def _on_result(self, result: FrameResult) -> None:
        self._latest_result = result
