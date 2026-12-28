"""Face detection: Haar cascade (variant K) and YuNet (variant S)."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import cv2
import numpy as np

from face_analysis.images import BgrImage, Landmarks, require_bgr
from face_analysis.models import YUNET, load_haar_frontal_face, load_verified


@dataclass(frozen=True, eq=False)
class Face:
    """A detected face. The box may reach outside the image."""

    x: float
    y: float
    width: float
    height: float
    # Right eye, left eye, nose tip, right and left mouth corner, as seen on the person
    landmarks: Landmarks | None = None
    score: float | None = None

    @property
    def center(self) -> tuple[float, float]:
        return self.x + self.width / 2, self.y + self.height / 2


class FaceDetector(Protocol):
    """Finds all faces in an image."""

    def detect(self, image: BgrImage) -> list[Face]: ...


class HaarDetector:
    """Viola-Jones detector with the frontal face cascade shipped with OpenCV.

    ``scale_factor`` and ``min_neighbors`` are OpenCV's defaults. ``min_size`` drops small false
    detections, such as parts of a larger face.
    """

    def __init__(
        self, *, scale_factor: float = 1.1, min_neighbors: int = 3, min_size: int = 60
    ) -> None:
        self._cascade = load_haar_frontal_face()
        self._scale_factor = scale_factor
        self._min_neighbors = min_neighbors
        self._min_size = min_size

    def detect(self, image: BgrImage) -> list[Face]:
        require_bgr(image)
        boxes = self._cascade.detectMultiScale(
            cv2.cvtColor(image, cv2.COLOR_BGR2GRAY),
            scaleFactor=self._scale_factor,
            minNeighbors=self._min_neighbors,
            minSize=(self._min_size, self._min_size),
        )
        return [Face(float(x), float(y), float(w), float(h)) for x, y, w, h in boxes]


class YuNetDetector:
    """YuNet neural detector; also returns five landmarks, which SFace needs for alignment.

    The score threshold of 0.8 was chosen on the development view of LFW, instead of OpenCV's
    default of 0.9 (experiments/yunet-threshold.md). The non-maximum suppression threshold is the
    default of OpenCV's ``FaceDetectorYN``.
    """

    def __init__(
        self, model_directory: Path, *, score_threshold: float = 0.8, nms_threshold: float = 0.3
    ) -> None:
        content = np.frombuffer(load_verified(YUNET, model_directory), dtype=np.uint8)
        self._detector = cv2.FaceDetectorYN.create(
            "onnx",
            content,
            np.empty(0, dtype=np.uint8),
            (320, 320),
            score_threshold,
            nms_threshold,
        )

    def detect(self, image: BgrImage) -> list[Face]:
        require_bgr(image)
        height, width = image.shape[:2]
        self._detector.setInputSize((width, height))
        _, rows = self._detector.detect(image)
        return parse_yunet_rows(rows)


def parse_yunet_rows(rows: cv2.typing.MatLike | None) -> list[Face]:
    """Convert YuNet output (box, five landmarks and score in each row) to faces."""
    if rows is None:
        return []
    return [
        Face(
            x=float(row[0]),
            y=float(row[1]),
            width=float(row[2]),
            height=float(row[3]),
            landmarks=np.asarray(row[4:14], dtype=np.float32).reshape(5, 2),
            score=float(row[14]),
        )
        for row in rows
    ]
