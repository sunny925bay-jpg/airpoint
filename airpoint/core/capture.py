from __future__ import annotations

import cv2


def enumerate_cameras(max_index: int = 8) -> list[int]:
    """Return indices of all working cameras found up to max_index."""
    available: list[int] = []
    for i in range(max_index):
        cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
        if cap.isOpened():
            available.append(i)
            cap.release()
    return available


class Camera:
    def __init__(self, index: int = 0, width: int = 640, height: int = 480, fps: int = 30) -> None:
        self._index = index
        self._width = width
        self._height = height
        self._fps = fps
        self._cap: cv2.VideoCapture | None = None

    @property
    def is_open(self) -> bool:
        return self._cap is not None and self._cap.isOpened()

    def open(self) -> bool:
        self._cap = cv2.VideoCapture(self._index, cv2.CAP_DSHOW)
        if not self._cap.isOpened():
            self._cap = None
            return False
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._height)
        self._cap.set(cv2.CAP_PROP_FPS, self._fps)
        return True

    def read(self) -> tuple[bool, cv2.typing.MatLike | None]:
        if not self.is_open:
            return False, None
        return self._cap.read()  # type: ignore[union-attr]

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None
