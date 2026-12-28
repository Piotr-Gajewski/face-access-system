from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from face_analysis import detection
from face_analysis.detection import Face, HaarDetector, YuNetDetector, parse_yunet_rows
from face_analysis.images import BgrImage


def drawn_face() -> BgrImage:
    """A drawing that is enough like a face for the cascade; no photo of a person is needed."""
    image = np.full((250, 250, 3), 90, dtype=np.uint8)
    cv2.ellipse(image, (125, 125), (55, 72), 0, 0, 360, (190, 190, 190), -1)
    for x in (103, 147):
        cv2.ellipse(image, (x, 110), (13, 7), 0, 0, 360, (60, 60, 60), -1)
        cv2.line(image, (x - 15, 95), (x + 15, 95), (70, 70, 70), 5)
    cv2.line(image, (125, 112), (125, 140), (225, 225, 225), 9)
    cv2.ellipse(image, (125, 165), (22, 6), 0, 0, 360, (90, 90, 90), -1)
    return cv2.GaussianBlur(image, (7, 7), 0).astype(np.uint8)


def test_haar_finds_a_drawn_face() -> None:
    faces = HaarDetector().detect(drawn_face())

    assert len(faces) == 1
    assert faces[0].center == pytest.approx((125, 130), abs=20)
    assert faces[0].landmarks is None


def test_haar_ignores_faces_below_the_minimum_size() -> None:
    assert HaarDetector(min_size=200).detect(drawn_face()) == []


def test_haar_finds_nothing_in_an_empty_image() -> None:
    assert HaarDetector().detect(np.zeros((250, 250, 3), dtype=np.uint8)) == []


def test_haar_rejects_an_invalid_image() -> None:
    with pytest.raises(ValueError, match="BGR image"):
        HaarDetector().detect(np.zeros((250, 250), dtype=np.uint8))
    with pytest.raises(ValueError, match="3 channels"):
        HaarDetector().detect(np.zeros((250, 250, 4), dtype=np.uint8))


def test_yunet_rows_become_faces() -> None:
    rows = np.arange(30, dtype=np.float32).reshape(2, 15)

    faces = parse_yunet_rows(rows)

    assert [(face.x, face.y, face.width, face.height) for face in faces] == [
        (0, 1, 2, 3),
        (15, 16, 17, 18),
    ]
    assert faces[0].landmarks is not None
    assert faces[0].landmarks.tolist() == [[4, 5], [6, 7], [8, 9], [10, 11], [12, 13]]
    assert faces[0].score == 14


def test_yunet_without_a_face_gives_no_rows() -> None:
    assert parse_yunet_rows(None) == []


@pytest.mark.parametrize(
    ("options", "thresholds"),
    [({}, (0.8, 0.3)), ({"score_threshold": 0.9, "nms_threshold": 0.4}, (0.9, 0.4))],
)
def test_yunet_thresholds(
    options: dict[str, float],
    thresholds: tuple[float, float],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    created: list[tuple[object, ...]] = []

    def create(*arguments: object) -> None:
        created.append(arguments)

    monkeypatch.setattr(detection, "load_verified", lambda model, directory: b"")
    monkeypatch.setattr(
        detection, "cv2", SimpleNamespace(FaceDetectorYN=SimpleNamespace(create=create))
    )

    YuNetDetector(tmp_path, **options)

    # The default score threshold was chosen on LFW (experiments/yunet-threshold.md)
    assert created[0][-2:] == thresholds


def test_center_of_a_face() -> None:
    assert Face(10, 20, 30, 40).center == (25, 40)
