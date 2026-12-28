"""Variant S with the real YuNet and SFace weights; skipped where they are absent, as in CI.

The weights are read from BIOMETRIC_MODEL_DIRECTORY, or from ~/data/models when it is not set.
Download them with ``uv run python -m face_analysis.models download ~/data/models``.
"""

import os
from pathlib import Path

import numpy as np
import pytest

from face_analysis.detection import Face
from face_analysis.embedding import FaceEmbedder, NoFaceError
from face_analysis.images import BgrImage
from face_analysis.models import DOWNLOADED
from face_analysis.sface import FACE_SIZE, REFERENCE_LANDMARKS, load_sface

MODEL_DIRECTORY = Path(
    os.environ.get("BIOMETRIC_MODEL_DIRECTORY") or Path.home() / "data" / "models"
).expanduser()

pytestmark = pytest.mark.skipif(
    not all((MODEL_DIRECTORY / model.filename).is_file() for model in DOWNLOADED),
    reason=f"the YuNet and SFace weights are not in {MODEL_DIRECTORY}",
)


class AlignedFaceDetector:
    """Reports one face whose landmarks are exactly where SFace expects them."""

    def detect(self, image: BgrImage) -> list[Face]:
        return [Face(0, 0, FACE_SIZE, FACE_SIZE, landmarks=REFERENCE_LANDMARKS, score=0.9)]


def test_yunet_finds_no_face_in_an_empty_image() -> None:
    embedder = FaceEmbedder.load(MODEL_DIRECTORY, min_face_size=60, background_ratio=0.5)
    gray = np.full((480, 640, 3), 128, dtype=np.uint8)

    with pytest.raises(NoFaceError):
        embedder.embed(gray)


def test_sface_returns_a_vector_of_length_one_for_an_aligned_image() -> None:
    embedder = FaceEmbedder(
        AlignedFaceDetector(),
        load_sface(MODEL_DIRECTORY),
        min_face_size=60,
        background_ratio=0.5,
    )
    rows, columns = np.mgrid[0:FACE_SIZE, 0:FACE_SIZE]
    aligned = np.stack([rows * 2, columns * 2, (rows + columns)], axis=-1).astype(np.uint8)

    result = embedder.embed(aligned)

    assert result.template.shape == (128,)
    assert np.isfinite(result.template).all()
    assert np.linalg.norm(result.template) == pytest.approx(1, abs=1e-5)
