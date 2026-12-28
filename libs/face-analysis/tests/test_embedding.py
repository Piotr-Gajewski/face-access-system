"""Variant S from an image to an embedding, with a fake detector and a fake network."""

from pathlib import Path

import numpy as np
import numpy.typing as npt
import pytest

from face_analysis import models
from face_analysis.detection import Face
from face_analysis.embedding import (
    FaceEmbedder,
    FaceEmbedding,
    FaceError,
    FaceTooSmallError,
    NoFaceError,
    SeveralFacesError,
    select_face,
)
from face_analysis.images import BgrImage, Template
from face_analysis.sface import FACE_SIZE, REFERENCE_LANDMARKS, align_face, sface_template


def face(x: float, y: float, width: float, height: float | None = None, score: float = 0.9) -> Face:
    """A face whose landmarks lie where SFace expects them, scaled into its box."""
    height = width if height is None else height
    scale = np.array([width, height], dtype=np.float32) / FACE_SIZE
    landmarks = (REFERENCE_LANDMARKS * scale + np.array([x, y], dtype=np.float32)).astype(
        np.float32
    )
    return Face(x, y, width, height, landmarks=landmarks, score=score)


class FakeDetector:
    def __init__(self, faces: list[Face]) -> None:
        self.faces = faces
        self.images: list[BgrImage] = []

    def detect(self, image: BgrImage) -> list[Face]:
        self.images.append(image)
        return self.faces


class FakeModel:
    """Returns the same vector for any input and keeps the inputs."""

    def __init__(self) -> None:
        self.blobs: list[npt.NDArray[np.float32]] = []

    def __call__(self, blob: npt.NDArray[np.float32], /) -> npt.NDArray[np.float32]:
        self.blobs.append(blob)
        return np.arange(1, 129, dtype=np.float32)[np.newaxis]


def image() -> BgrImage:
    picture: BgrImage = np.random.default_rng(0).integers(0, 256, (300, 400, 3), dtype=np.uint8)
    return picture


def embedder(
    faces: list[Face], *, min_face_size: float = 60, background_ratio: float = 0.5
) -> tuple[FaceEmbedder, FakeDetector, FakeModel]:
    detector, model = FakeDetector(faces), FakeModel()
    return (
        FaceEmbedder(
            detector, model, min_face_size=min_face_size, background_ratio=background_ratio
        ),
        detector,
        model,
    )


# select_face


def test_no_face_is_an_error() -> None:
    with pytest.raises(NoFaceError):
        select_face([], min_size=60, background_ratio=0.5)


def test_one_face_is_returned() -> None:
    only = face(10, 10, 100)

    assert select_face([only], min_size=60, background_ratio=0.5) is only


@pytest.mark.parametrize("order", [1, -1])
def test_much_smaller_faces_are_background(order: int) -> None:
    main = face(10, 10, 100)
    background = [face(200, 10, 49.9), face(250, 100, 20)]

    faces = [main, *background][::order]

    assert select_face(faces, min_size=60, background_ratio=0.5) is main


@pytest.mark.parametrize("order", [1, -1])
def test_face_of_exactly_the_ratio_counts_as_a_second_person(order: int) -> None:
    faces = [face(10, 10, 100), face(200, 10, 50)][::order]

    with pytest.raises(SeveralFacesError):
        select_face(faces, min_size=60, background_ratio=0.5)


def test_two_faces_of_the_same_size_are_an_error() -> None:
    with pytest.raises(SeveralFacesError):
        select_face([face(10, 10, 100), face(200, 10, 100)], min_size=60, background_ratio=0.5)


def test_ratio_of_one_ignores_any_smaller_face() -> None:
    main = face(10, 10, 100)

    assert select_face([face(200, 10, 99), main], min_size=60, background_ratio=1) is main


def test_ratio_decides_what_is_background() -> None:
    main, other = face(10, 10, 100), face(200, 10, 60)

    assert select_face([main, other], min_size=60, background_ratio=0.7) is main
    with pytest.raises(SeveralFacesError):
        select_face([main, other], min_size=60, background_ratio=0.5)


def test_size_of_a_face_is_the_shorter_side_of_its_box() -> None:
    # 200 x 30 has the larger area, but its size is 30; the main face is the 80 x 80 one
    main, flat = face(10, 10, 80), face(200, 10, 200, 30)

    assert select_face([flat, main], min_size=60, background_ratio=0.5) is main


def test_wide_and_flat_face_is_too_small() -> None:
    with pytest.raises(FaceTooSmallError):
        select_face([face(10, 10, 200, 59)], min_size=60, background_ratio=0.5)


def test_face_of_exactly_the_minimum_size_is_accepted() -> None:
    only = face(10, 10, 60)

    assert select_face([only], min_size=60, background_ratio=0.5) is only


def test_face_below_the_minimum_size_is_too_small() -> None:
    with pytest.raises(FaceTooSmallError):
        select_face([face(10, 10, 59.9)], min_size=60, background_ratio=0.5)


def test_several_small_faces_are_several_faces_not_too_small() -> None:
    with pytest.raises(SeveralFacesError):
        select_face([face(10, 10, 30), face(100, 10, 30)], min_size=60, background_ratio=0.5)


def test_small_main_face_with_background_is_too_small() -> None:
    with pytest.raises(FaceTooSmallError):
        select_face([face(10, 10, 50), face(100, 10, 10)], min_size=60, background_ratio=0.5)


def test_every_face_error_is_a_face_error() -> None:
    for error in (NoFaceError, SeveralFacesError, FaceTooSmallError):
        assert issubclass(error, FaceError)


# FaceEmbedder


def test_embedding_is_the_sface_template_of_the_aligned_main_face() -> None:
    main = face(40, 30, 150, score=0.87)
    background = face(300, 200, 40, score=0.99)
    picture = image()
    face_embedder, detector, model = embedder([background, main])

    result = face_embedder.embed(picture)

    assert len(detector.images) == 1
    assert np.array_equal(detector.images[0], picture)
    expected_model = FakeModel()
    assert main.landmarks is not None
    expected = sface_template(expected_model, align_face(picture, main.landmarks))
    assert len(model.blobs) == 1
    assert np.array_equal(model.blobs[0], expected_model.blobs[0])
    assert result.template.dtype == np.float32
    assert np.array_equal(result.template, expected)
    assert np.linalg.norm(result.template) == pytest.approx(1)
    assert result.confidence == pytest.approx(0.87)
    assert isinstance(result.confidence, float)


def test_embedder_without_a_face_raises_and_does_not_run_the_model() -> None:
    face_embedder, _, model = embedder([])

    with pytest.raises(NoFaceError):
        face_embedder.embed(image())

    assert model.blobs == []


def test_embedder_with_two_people_raises_and_does_not_run_the_model() -> None:
    face_embedder, _, model = embedder([face(10, 10, 100), face(200, 10, 90)])

    with pytest.raises(SeveralFacesError):
        face_embedder.embed(image())

    assert model.blobs == []


def test_embedder_uses_its_minimum_face_size() -> None:
    small = face(10, 10, 80)

    assert embedder([small], min_face_size=80)[0].embed(image()).confidence == pytest.approx(0.9)
    with pytest.raises(FaceTooSmallError):
        embedder([small], min_face_size=81)[0].embed(image())


def test_embedder_uses_its_background_ratio() -> None:
    faces = [face(10, 10, 100), face(200, 10, 60)]

    assert embedder(faces, background_ratio=0.7)[0].embed(image()).confidence == pytest.approx(0.9)
    with pytest.raises(SeveralFacesError):
        embedder(faces, background_ratio=0.5)[0].embed(image())


def test_repr_of_an_embedding_shows_no_values() -> None:
    template: Template = np.full(128, 0.0883883461356163, dtype=np.float32)

    text = repr(FaceEmbedding(template=template, confidence=0.5)) + str(
        FaceEmbedding(template=template, confidence=0.5)
    )

    assert "0.0883" not in text


def test_load_fails_without_the_weights(tmp_path: Path) -> None:
    with pytest.raises(models.ModelError, match="not found"):
        FaceEmbedder.load(tmp_path, min_face_size=60, background_ratio=0.5)


def test_load_fails_when_the_weights_have_another_checksum(tmp_path: Path) -> None:
    for model in models.DOWNLOADED:
        (tmp_path / model.filename).write_bytes(b"not the expected weights")

    with pytest.raises(models.ModelError, match="checksum mismatch"):
        FaceEmbedder.load(tmp_path, min_face_size=60, background_ratio=0.5)
