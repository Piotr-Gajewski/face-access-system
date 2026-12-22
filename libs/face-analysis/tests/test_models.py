import dataclasses
import hashlib
import re
from pathlib import Path

import cv2
import cv2.data
import numpy as np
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


def test_haar_cascade_from_verified_bytes_detects_like_the_file_opened_by_opencv() -> None:
    noise = np.random.default_rng(0).integers(0, 256, (240, 320), dtype=np.uint8)
    by_path = cv2.CascadeClassifier(
        str(Path(cv2.data.haarcascades) / models.HAAR_FRONTAL_FACE.filename)
    )

    from_memory = models.load_haar_frontal_face().detectMultiScale(noise, minNeighbors=0)
    from_file = by_path.detectMultiScale(noise, minNeighbors=0)

    assert len(from_memory) > 0
    assert np.array_equal(from_memory, from_file)


def test_other_haar_cascade_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    other = dataclasses.replace(models.HAAR_FRONTAL_FACE, sha256="0" * 64)
    monkeypatch.setattr(models, "HAAR_FRONTAL_FACE", other)

    with pytest.raises(models.ModelError, match="checksum mismatch"):
        models.load_haar_frontal_face()


def test_haar_cascade_that_opencv_cannot_read_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    empty = b'<?xml version="1.0"?>\n<opencv_storage>\n</opencv_storage>\n'
    monkeypatch.setattr(models, "load_verified", lambda model, directory: empty)

    with pytest.raises(models.ModelError, match="could not be read"):
        models.load_haar_frontal_face()


def test_download_fetches_each_downloaded_model_into_the_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fetched: list[tuple[str, str, Path]] = []
    monkeypatch.setattr(models, "fetch", lambda *call: fetched.append(call))

    models.main(["download", str(tmp_path)])

    assert fetched == [
        (models.YUNET.url, models.YUNET.sha256, tmp_path / models.YUNET.filename),
        (models.SFACE.url, models.SFACE.sha256, tmp_path / models.SFACE.filename),
    ]
    assert models.SFACE.sha256 in capsys.readouterr().out


def test_download_needs_a_directory() -> None:
    with pytest.raises(SystemExit):
        models.main(["download"])


def test_every_source_is_pinned_and_served_over_https() -> None:
    for model in models.MODELS:
        assert model.url.startswith("https://")
        assert re.search(r"/[0-9a-f]{40}/", model.url), model.name
