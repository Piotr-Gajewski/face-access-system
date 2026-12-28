"""Variant S from an image to an embedding: detect, choose the face, align, run SFace."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Self

from face_analysis.detection import Face, FaceDetector, YuNetDetector
from face_analysis.images import BgrImage, Template
from face_analysis.sface import EmbeddingModel, align_face, load_sface, sface_template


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
    if not faces:
        raise NoFaceError("no face was found")
    main = max(faces, key=_size)
    relevant = [face for face in faces if _size(face) >= background_ratio * _size(main)]
    if len(relevant) > 1:
        raise SeveralFacesError(f"{len(relevant)} faces of similar size were found")
    if _size(main) < min_size:
        raise FaceTooSmallError(f"the face is {_size(main):.0f} pixels, the minimum is {min_size}")
    return main


def _size(face: Face) -> float:
    return min(face.width, face.height)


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
        self._detector = detector
        self._model = model
        self._min_face_size = min_face_size
        self._background_ratio = background_ratio

    @classmethod
    def load(cls, model_directory: Path, *, min_face_size: float, background_ratio: float) -> Self:
        """Load YuNet and SFace; raise ``ModelError`` if one is missing or has another checksum."""
        return cls(
            YuNetDetector(model_directory),
            load_sface(model_directory),
            min_face_size=min_face_size,
            background_ratio=background_ratio,
        )

    def embed(self, image: BgrImage) -> FaceEmbedding:
        """Return the embedding of the main face and the confidence of its detection."""
        face = select_face(
            self._detector.detect(image),
            min_size=self._min_face_size,
            background_ratio=self._background_ratio,
        )
        if face.landmarks is None or face.score is None:
            raise ValueError("the detector gives no landmarks or no score")
        template = sface_template(self._model, align_face(image, face.landmarks))
        return FaceEmbedding(template, face.score)
