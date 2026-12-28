"""Variant S from an image to an embedding: detect, choose the face, align, run SFace."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Self

from face_analysis.detection import Face, FaceDetector
from face_analysis.images import BgrImage, Template
from face_analysis.sface import EmbeddingModel


class FaceError(Exception):
    """The image does not show one face that can be used."""


class NoFaceError(FaceError):
    """No face was detected."""


class SeveralFacesError(FaceError):
    """More than one face could be the person in front of the camera."""


class FaceTooSmallError(FaceError):
    """The face is smaller than the minimum size."""


@dataclass(frozen=True, eq=False)
class FaceEmbedding:
    """The embedding of the only relevant face in an image, of length 1."""

    # Not in repr, so that it cannot reach a log by accident
    template: Template = field(repr=False)
    confidence: float


def select_face(faces: Sequence[Face], *, min_size: float, background_ratio: float) -> Face:
    """Return the main face, or raise a ``FaceError``.

    The size of a face is the shorter side of its box. The main face is the largest one. Faces
    smaller than ``background_ratio`` times the main face are background and are ignored; any
    other additional face raises ``SeveralFacesError``, because the choice would be a guess.
    Only then is the main face compared with ``min_size``: a smaller one raises
    ``FaceTooSmallError``, one of exactly ``min_size`` is accepted.
    """
    raise NotImplementedError


class FaceEmbedder:
    """Turns an image into the SFace embedding of its main face.

    Not safe for concurrent use: the detector keeps the size of the image it works on.
    """

    def __init__(
        self,
        detector: FaceDetector,
        model: EmbeddingModel,
        *,
        min_face_size: float,
        background_ratio: float,
    ) -> None:
        raise NotImplementedError

    @classmethod
    def load(cls, model_directory: Path, *, min_face_size: float, background_ratio: float) -> Self:
        """Load YuNet and SFace; raise ``ModelError`` if one is missing or has another checksum."""
        raise NotImplementedError

    def embed(self, image: BgrImage) -> FaceEmbedding:
        """Return the embedding of the main face and the confidence of its detection."""
        raise NotImplementedError
