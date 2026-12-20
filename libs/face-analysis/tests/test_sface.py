import numpy as np
import numpy.typing as npt
import pytest
from hypothesis import given
from hypothesis import strategies as st

from face_analysis import sface
from face_analysis.images import Landmarks


def move(points: npt.NDArray[np.float64], angle: float, scale: float, shift: float) -> Landmarks:
    rotation = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    moved: Landmarks = (scale * points @ rotation.T + shift).astype(np.float32)
    return moved


@given(angle=st.floats(-3.1, 3.1), scale=st.floats(0.2, 10), shift=st.floats(-300, 300))
def test_alignment_undoes_rotation_scale_and_shift(
    angle: float, scale: float, shift: float
) -> None:
    landmarks = move(sface.REFERENCE_LANDMARKS.astype(np.float64), angle, scale, shift)

    matrix = sface.alignment_matrix(landmarks)
    mapped = landmarks @ matrix[:, :2].T + matrix[:, 2]

    np.testing.assert_allclose(mapped, sface.REFERENCE_LANDMARKS, atol=0.01)


def test_alignment_never_mirrors_a_face() -> None:
    mirrored = sface.REFERENCE_LANDMARKS * np.array([-1, 1], dtype=np.float32)

    assert np.linalg.det(sface.alignment_matrix(mirrored)[:, :2]) > 0


def test_alignment_rejects_unusable_landmarks() -> None:
    with pytest.raises(ValueError, match="same point"):
        sface.alignment_matrix(np.ones((5, 2), dtype=np.float32))
    with pytest.raises(ValueError, match="five finite"):
        sface.alignment_matrix(np.full((5, 2), np.nan, dtype=np.float32))
    with pytest.raises(ValueError, match="five finite"):
        sface.alignment_matrix(np.ones((4, 2), dtype=np.float32))


def test_aligned_face_has_its_landmarks_at_the_reference_points() -> None:
    image = np.zeros((300, 300, 3), dtype=np.uint8)
    landmarks = move(sface.REFERENCE_LANDMARKS.astype(np.float64), 0.0, 2.0, 40.0)
    x, y = landmarks[2]  # nose
    image[round(y) - 3 : round(y) + 4, round(x) - 3 : round(x) + 4] = 255

    aligned = sface.align_face(image, landmarks)

    assert aligned.shape == (112, 112, 3)
    rows, columns = np.nonzero(aligned[:, :, 0] > 128)
    np.testing.assert_allclose([columns.mean(), rows.mean()], sface.REFERENCE_LANDMARKS[2], atol=1)


def test_template_gets_rgb_input_and_has_length_one() -> None:
    blobs = []

    def model(blob: npt.NDArray[np.float32], /) -> npt.NDArray[np.float32]:
        blobs.append(blob)
        return np.arange(128, dtype=np.float32)[np.newaxis]

    aligned = np.zeros((112, 112, 3), dtype=np.uint8)
    aligned[:, :, 2] = 255  # red in BGR

    template = sface.sface_template(model, aligned)

    assert blobs[0].shape == (1, 3, 112, 112)
    assert blobs[0][0, :, 0, 0].tolist() == [255, 0, 0]
    assert np.linalg.norm(template) == pytest.approx(1)
    assert template.dtype == np.float32


@pytest.mark.parametrize("value", [0.0, np.nan])
def test_invalid_embedding_is_rejected(value: float) -> None:
    with pytest.raises(ValueError, match="invalid embedding"):
        sface.sface_template(
            lambda blob: np.full((1, 128), value, dtype=np.float32),
            np.zeros((112, 112, 3), dtype=np.uint8),
        )


def test_template_rejects_a_face_that_is_not_aligned() -> None:
    with pytest.raises(ValueError, match="aligned face"):
        sface.sface_template(
            lambda blob: np.ones((1, 128), dtype=np.float32),
            np.zeros((100, 100, 3), dtype=np.uint8),
        )


def test_cosine_distance() -> None:
    a = np.array([1, 0], dtype=np.float32)

    assert sface.cosine_distance(a, a) == 0
    assert sface.cosine_distance(a, np.array([0, 1], dtype=np.float32)) == 1
    assert sface.cosine_distance(a, -a) == 2
