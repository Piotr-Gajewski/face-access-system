"""The service with the real YuNet and SFace weights; skipped where they are absent, as in CI.

The weights are read from BIOMETRIC_MODEL_DIRECTORY, or from ~/data/models when it is not set.
Download them with ``uv run python -m face_analysis.models download ~/data/models``.
"""

import os
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from biometric_service.app import create_app
from biometric_service.problems import MEDIA_TYPE, TYPE_PREFIX
from biometric_service.settings import Settings
from face_analysis.models import DOWNLOADED

MODEL_DIRECTORY = Path(
    os.environ.get("BIOMETRIC_MODEL_DIRECTORY") or Path.home() / "data" / "models"
).expanduser()

pytestmark = pytest.mark.skipif(
    not all((MODEL_DIRECTORY / model.filename).is_file() for model in DOWNLOADED),
    reason=f"the YuNet and SFace weights are not in {MODEL_DIRECTORY}",
)


def test_image_without_a_face_gives_no_face() -> None:
    encoded, png = cv2.imencode(".png", np.full((480, 640, 3), 128, dtype=np.uint8))
    assert encoded

    with TestClient(create_app(Settings(model_directory=MODEL_DIRECTORY))) as client:
        response = client.post(
            "/embeddings",
            params={"variant": "S"},
            content=png.tobytes(),
            headers={"Content-Type": "image/png"},
        )

    assert response.status_code == 422, response.text
    assert response.headers["content-type"].split(";")[0] == MEDIA_TYPE
    assert response.json()["type"] == TYPE_PREFIX + "no-face"
