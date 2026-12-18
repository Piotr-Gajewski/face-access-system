import hashlib
from pathlib import Path

import pytest

from face_analysis import models
from face_analysis.detection import YuNetDetector
from face_analysis.sface import load_sface

CONTENT = b"weights"
MODEL = models.Model(
    name="Test",
    version="1",
    filename="test.onnx",
    sha256=hashlib.sha256(CONTENT).hexdigest(),
    licence="MIT",
    url="https://example.org/test.onnx",
)


def test_verified_content_is_returned(tmp_path: Path) -> None:
    (tmp_path / MODEL.filename).write_bytes(CONTENT)

    assert models.load_verified(MODEL, tmp_path) == CONTENT


def test_changed_file_is_rejected(tmp_path: Path) -> None:
    (tmp_path / MODEL.filename).write_bytes(CONTENT + b"!")

    with pytest.raises(models.ModelError, match="checksum mismatch"):
        models.load_verified(MODEL, tmp_path)


def test_detector_and_recognizer_do_not_start_without_their_model(tmp_path: Path) -> None:
    with pytest.raises(models.ModelError, match="YuNet 2023mar not found"):
        YuNetDetector(tmp_path)
    with pytest.raises(models.ModelError, match="SFace 2021dec not found"):
        load_sface(tmp_path)


def test_haar_cascade_shipped_with_opencv_is_the_expected_one() -> None:
    assert models.haar_frontal_face_path().is_file()


def test_other_haar_cascade_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(models, "HAAR_FRONTAL_FACE_SHA256", "0" * 64)

    with pytest.raises(models.ModelError, match="checksum mismatch"):
        models.haar_frontal_face_path()
