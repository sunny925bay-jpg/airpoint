from __future__ import annotations

import math

from airpoint.core.landmarks import LandmarkPoint


def dist(a: LandmarkPoint, b: LandmarkPoint) -> float:
    return math.sqrt((a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2)


def hand_scale(landmarks: list[LandmarkPoint]) -> float:
    """Reference length: dist(L0 wrist, L9 middle MCP). Never zero-divide against this."""
    return dist(landmarks[0], landmarks[9])


def normalized_dist(a: LandmarkPoint, b: LandmarkPoint, landmarks: list[LandmarkPoint]) -> float:
    scale = hand_scale(landmarks)
    if scale < 1e-6:
        return 0.0
    return dist(a, b) / scale


def is_finger_extended(tip: LandmarkPoint, pip: LandmarkPoint, wrist: LandmarkPoint, landmarks: list[LandmarkPoint]) -> bool:
    """Standard extension test: tip further from wrist than pip, scale-normalized."""
    scale = hand_scale(landmarks)
    if scale < 1e-6:
        return False
    return dist(wrist, tip) > dist(wrist, pip) * 0.95


def is_thumb_extended(landmarks: list[LandmarkPoint]) -> bool:
    """Thumb folds across the palm, so compare L4-L17 vs L2-L17."""
    return dist(landmarks[4], landmarks[17]) > dist(landmarks[2], landmarks[17])
