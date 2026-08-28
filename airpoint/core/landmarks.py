from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import mediapipe as mp
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python.vision import (
    HandLandmarker,
    HandLandmarkerOptions,
    HandLandmarkerResult,
    RunningMode,
)

from airpoint.resources import resource_path

MODEL_PATH = resource_path("models/hand_landmarker.task")


@dataclass
class LandmarkPoint:
    x: float  # normalized 0..1
    y: float
    z: float


@dataclass
class HandResult:
    landmarks: list[LandmarkPoint]          # 21 points
    handedness: str                          # "Left" or "Right"
    confidence: float
    timestamp_ms: int


@dataclass
class FrameResult:
    hands: list[HandResult] = field(default_factory=list)
    timestamp_ms: int = 0


class LandmarkDetector:
    """Wraps MediaPipe HandLandmarker in LIVE_STREAM mode.

    Call push_frame() from the worker thread; results arrive via the
    on_result callback (also on the worker thread).
    """

    def __init__(self, on_result: Callable[[FrameResult], None], num_hands: int = 1) -> None:
        self._callback = on_result
        options = HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(MODEL_PATH)),
            running_mode=RunningMode.LIVE_STREAM,
            num_hands=num_hands,
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
            result_callback=self._on_mp_result,
        )
        self._detector = HandLandmarker.create_from_options(options)

    def push_frame(self, frame_bgr, timestamp_ms: int) -> None:
        rgb = frame_bgr[:, :, ::-1]  # BGR → RGB (no copy via negative stride)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb.copy())
        self._detector.detect_async(mp_image, timestamp_ms)

    def close(self) -> None:
        self._detector.close()

    def _on_mp_result(
        self,
        result: HandLandmarkerResult,
        output_image: mp.Image,
        timestamp_ms: int,
    ) -> None:
        hands: list[HandResult] = []
        for i, lm_list in enumerate(result.hand_landmarks):
            handedness = result.handedness[i][0].display_name if result.handedness else "Unknown"
            confidence = result.handedness[i][0].score if result.handedness else 0.0
            landmarks = [LandmarkPoint(lm.x, lm.y, lm.z) for lm in lm_list]
            hands.append(HandResult(
                landmarks=landmarks,
                handedness=handedness,
                confidence=confidence,
                timestamp_ms=timestamp_ms,
            ))
        self._callback(FrameResult(hands=hands, timestamp_ms=timestamp_ms))
