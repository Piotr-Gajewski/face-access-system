"""Model files: where they come from and how they are loaded.

Weights are never committed. They are loaded from a directory outside the repository, and only
after their SHA-256 checksum has been verified. Every model is built from the verified bytes,
never by opening its file again. The registry with licences and training data is
``docs/models/README.md``; a test keeps it in step with this module.

Download the weights with ``python -m face_analysis.models download <directory>``.
"""

import argparse
import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import cv2
import cv2.data

from face_analysis.files import fetch

_ZOO_COMMIT = "48b10fa505aeb51fbd127fc60a5c660040e823b7"
_ZOO = f"https://media.githubusercontent.com/media/opencv/opencv_zoo/{_ZOO_COMMIT}/models"
# Small text files are not in Git LFS, so they have another address than the weights.
_ZOO_TEXT = f"https://raw.githubusercontent.com/opencv/opencv_zoo/{_ZOO_COMMIT}/models"
# The commit of the tag 4.14.0, whose wheel ships the cascade.
_OPENCV_COMMIT = "0654a42e19215ef25b1d367d822f3c630447e7c7"


class ModelError(Exception):
    """A model file is missing or is not the expected one."""


@dataclass(frozen=True)
class LicenceFile:
    """The licence text that has to accompany a model file when it is passed on."""

    filename: str
    sha256: str
    url: str


@dataclass(frozen=True)
class Model:
    """One model file, identified by its checksum. ``url`` is its source, pinned to a commit.

    ``licence_file`` is set for the models that ``download`` fetches.
    """

    name: str
    version: str
    filename: str
    sha256: str
    licence: str
    url: str
    licence_file: LicenceFile | None = None


YUNET = Model(
    name="YuNet",
    version="2023mar",
    filename="face_detection_yunet_2023mar.onnx",
    sha256="8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    licence="MIT",
    url=f"{_ZOO}/face_detection_yunet/face_detection_yunet_2023mar.onnx",
    licence_file=LicenceFile(
        filename="face_detection_yunet_2023mar.LICENSE",
        sha256="c83b8120c50ccbd4c4f96edf53141bdd566ebb8f8e9227e415326aa1b1aba958",
        url=f"{_ZOO_TEXT}/face_detection_yunet/LICENSE",
    ),
)

SFACE = Model(
    name="SFace",
    version="2021dec",
    filename="face_recognition_sface_2021dec.onnx",
    sha256="0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
    licence="Apache-2.0",
    url=f"{_ZOO}/face_recognition_sface/face_recognition_sface_2021dec.onnx",
    licence_file=LicenceFile(
        filename="face_recognition_sface_2021dec.LICENSE",
        sha256="cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
        url=f"{_ZOO_TEXT}/face_recognition_sface/LICENSE",
    ),
)

# Not downloaded: the opencv-python-headless wheel ships the same file.
HAAR_FRONTAL_FACE = Model(
    name="Haar frontal face cascade",
    version="OpenCV 4.14.0",
    filename="haarcascade_frontalface_default.xml",
    sha256="0f7d4527844eb514d4a4948e822da90fbb16a34a0bbbbc6adc6498747a5aafb0",
    licence="Intel License Agreement",
    url=(
        f"https://raw.githubusercontent.com/opencv/opencv/{_OPENCV_COMMIT}"
        "/data/haarcascades/haarcascade_frontalface_default.xml"
    ),
)

MODELS = (YUNET, SFACE, HAAR_FRONTAL_FACE)
DOWNLOADED = (YUNET, SFACE)


def load_verified(model: Model, directory: Path) -> bytes:
    """Return the content of the model file, or raise ``ModelError`` if it is not the expected one.

    The caller builds the model from these bytes, so the verified content is what runs.
    """
    path = directory / model.filename
    try:
        content = path.read_bytes()
    except FileNotFoundError as error:
        raise ModelError(f"{model.name} {model.version} not found: {path}") from error
    actual = hashlib.sha256(content).hexdigest()
    if actual != model.sha256:
        raise ModelError(f"checksum mismatch for {path}: expected {model.sha256}, got {actual}")
    return content


def load_haar_frontal_face() -> cv2.CascadeClassifier:
    """Return the Haar cascade that OpenCV ships, built from the bytes whose checksum was verified."""
    content = load_verified(HAAR_FRONTAL_FACE, Path(cv2.data.haarcascades))
    storage = cv2.FileStorage(
        content.decode("utf-8"), cv2.FILE_STORAGE_READ | cv2.FILE_STORAGE_MEMORY
    )
    cascade = cv2.CascadeClassifier()
    try:
        loaded = cascade.read(storage.getFirstTopLevelNode())
    finally:
        storage.release()
    if not loaded or cascade.empty():
        raise ModelError(f"{HAAR_FRONTAL_FACE.name} could not be read")
    return cascade


def download(directory: Path) -> None:
    """Download the weights not shipped with a package and their licences; verify the checksums.

    A file that is already there is verified, not downloaded again.
    """
    for model in DOWNLOADED:
        fetch(model.url, model.sha256, directory / model.filename)
        licence = model.licence_file
        if licence is not None:
            fetch(licence.url, licence.sha256, directory / licence.filename)


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m face_analysis.models")
    commands = parser.add_subparsers(dest="command", required=True)
    download_command = commands.add_parser(
        "download",
        help="download the weights and their licences into a directory and verify their checksums",
    )
    download_command.add_argument("directory", type=Path)
    options = parser.parse_args(arguments)
    download(options.directory)
    for model in DOWNLOADED:
        print(f"{model.filename}: {model.sha256}")


if __name__ == "__main__":
    main()
