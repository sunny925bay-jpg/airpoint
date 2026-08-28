from __future__ import annotations

import time
from enum import Enum, auto

from airpoint.core.geometry import dist, hand_scale, is_finger_extended, is_thumb_extended
from airpoint.core.landmarks import LandmarkPoint

# Landmark indices
_W = 0          # wrist
_T_TIP, _T_MCP = 4, 2     # thumb tip, thumb MCP
_I_TIP, _I_PIP = 8, 6     # index tip, pip
_M_TIP, _M_PIP = 12, 10   # middle tip, pip
_R_TIP, _R_PIP = 16, 14   # ring tip, pip
_P_TIP, _P_PIP = 20, 18   # pinky tip, pip


class Pose(Enum):
    UNKNOWN      = auto()
    OPEN_PALM    = auto()   # all four fingers extended — engage pose
    FIST         = auto()   # none extended — disengage pose
    POINT        = auto()   # index only
    PEACE        = auto()   # index + middle
    PINCH_INDEX  = auto()   # dist(L4,L8)/scale < threshold
    PINCH_MIDDLE = auto()   # dist(L4,L12)/scale < threshold, index not pinched
    THUMBS_UP    = auto()   # thumb up, others curled, tip above wrist


def classify(landmarks: list[LandmarkPoint], pinch_engage: float = 0.34) -> Pose:
    """Pure function: 21 landmarks → Pose. No state, no I/O."""
    if len(landmarks) < 21:
        return Pose.UNKNOWN

    scale = hand_scale(landmarks)
    if scale < 1e-6:
        return Pose.UNKNOWN

    wrist = landmarks[_W]

    # Pinch checks take priority over extension-based poses
    idx_ratio = dist(landmarks[_T_TIP], landmarks[_I_TIP]) / scale
    mid_ratio = dist(landmarks[_T_TIP], landmarks[_M_TIP]) / scale

    if idx_ratio < pinch_engage:
        return Pose.PINCH_INDEX
    if mid_ratio < pinch_engage:
        return Pose.PINCH_MIDDLE

    # Extension flags
    thumb = is_thumb_extended(landmarks)
    idx   = is_finger_extended(landmarks[_I_TIP], landmarks[_I_PIP], wrist, landmarks)
    mid   = is_finger_extended(landmarks[_M_TIP], landmarks[_M_PIP], wrist, landmarks)
    ring  = is_finger_extended(landmarks[_R_TIP], landmarks[_R_PIP], wrist, landmarks)
    pinky = is_finger_extended(landmarks[_P_TIP], landmarks[_P_PIP], wrist, landmarks)

    n_extended = sum([idx, mid, ring, pinky])

    if n_extended == 4:
        return Pose.OPEN_PALM

    if n_extended == 0:
        # Thumb extended and pointing up = thumbs-up (y decreases upward in camera space)
        if thumb and landmarks[_T_TIP].y < wrist.y:
            return Pose.THUMBS_UP
        return Pose.FIST

    if idx and not mid and not ring and not pinky:
        return Pose.POINT

    if idx and mid and not ring and not pinky:
        return Pose.PEACE

    return Pose.UNKNOWN


class PoseClassifier:
    """Stateful wrapper: classify() + debounce + per-pose cooldown.

    FIST has a higher debounce requirement so brief FIST-like frames during
    a pinch gesture cannot accidentally trigger disengage.
    """

    DEBOUNCE_FRAMES = 2       # general: 2 consecutive frames to confirm
    COOLDOWN_S      = 0.20    # general: minimum gap between same-pose re-fires
    ENGAGE_HOLD_S   = 0.5     # OPEN_PALM hold time before engage fires

    # FIST-specific overrides: needs more evidence to avoid pinch transition misfires
    _FIST_DEBOUNCE  = 8
    _FIST_COOLDOWN  = 0.8

    def __init__(self, pinch_engage: float = 0.34) -> None:
        self._engage = pinch_engage
        self._candidate = Pose.UNKNOWN
        self._candidate_frames = 0
        self._confirmed = Pose.UNKNOWN
        self._cooldowns: dict[Pose, float] = {}
        self._confirmed_at = 0.0

    def update(self, landmarks: list[LandmarkPoint]) -> Pose | None:
        """Returns the newly confirmed Pose on a transition, else None."""
        raw = classify(landmarks, self._engage)

        if raw == self._candidate:
            self._candidate_frames += 1
        else:
            self._candidate = raw
            self._candidate_frames = 1

        debounce = self._FIST_DEBOUNCE if raw == Pose.FIST else self.DEBOUNCE_FRAMES
        if self._candidate_frames < debounce:
            return None
        if raw == self._confirmed:
            return None

        now = time.monotonic()
        cooldown = self._FIST_COOLDOWN if raw == Pose.FIST else self.COOLDOWN_S
        if now - self._cooldowns.get(raw, 0.0) < cooldown:
            return None

        self._cooldowns[self._confirmed] = now
        self._confirmed = raw
        self._confirmed_at = now
        return raw

    def engage_ready(self) -> bool:
        """True when OPEN_PALM has been confirmed and held for ENGAGE_HOLD_S."""
        return (
            self._confirmed == Pose.OPEN_PALM
            and time.monotonic() - self._confirmed_at >= self.ENGAGE_HOLD_S
        )

    @property
    def current(self) -> Pose:
        return self._confirmed
