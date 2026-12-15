"""Model files: where they come from and how they are loaded.

Weights are never committed. They are loaded from a directory outside the repository, and only
after their SHA-256 checksum has been verified.
"""

import hashlib
from dataclasses import dataclass
from pathlib import Path

import cv2.data

_ZOO_COMMIT = "48b10fa505aeb51fbd127fc60a5c660040e823b7"
_ZOO = f"https://media.githubusercontent.com/media/opencv/opencv_zoo/{_ZOO_COMMIT}/models"


class ModelError(Exception):
    """A model file is missing or is not the expected one."""


@dataclass(frozen=True)
class Model:
    """One model file, identified by its checksum."""

    name: str
    version: str
    filename: str
    sha256: str
    licence: str
    url: str


YUNET = Model(
    name="YuNet",
    version="2023mar",
    filename="face_detection_yunet_2023mar.onnx",
    sha256="8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    licence="MIT",
    url=f"{_ZOO}/face_detection_yunet/face_detection_yunet_2023mar.onnx",
)

SFACE = Model(
    name="SFace",
    version="2021dec",
    filename="face_recognition_sface_2021dec.onnx",
    sha256="0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
    licence="Apache-2.0",
    url=f"{_ZOO}/face_recognition_sface/face_recognition_sface_2021dec.onnx",
)

HAAR_FRONTAL_FACE_SHA256 = "0f7d4527844eb514d4a4948e822da90fbb16a34a0bbbbc6adc6498747a5aafb0"


def load_verified(model: Model, directory: Path) -> bytes:
    """Return the content of the model file, or raise ``ModelError`` if it is not the expected one.

    The caller builds the model from these bytes, so the verified content is what runs.
    """
    path = directory / model.filename
    try:
        content = path.read_bytes()
    except FileNotFoundError as error:
        raise ModelError(f"{model.name} {model.version} not found: {path}") from error
    _verify(content, model.sha256, str(path))
    return content


def haar_frontal_face_path() -> Path:
    """Return the Haar cascade that OpenCV ships, after verifying its checksum."""
    path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
    _verify(path.read_bytes(), HAAR_FRONTAL_FACE_SHA256, str(path))
    return path


def _verify(content: bytes, expected: str, source: str) -> None:
    actual = hashlib.sha256(content).hexdigest()
    if actual != expected:
        raise ModelError(f"checksum mismatch for {source}: expected {expected}, got {actual}")
