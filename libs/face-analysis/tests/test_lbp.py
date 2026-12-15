from collections.abc import Callable

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from hypothesis.extra import numpy as hnp

from face_analysis import lbp
from face_analysis.detection import Face
from face_analysis.images import GrayImage, Template

FACE = (lbp.FACE_SIZE, lbp.FACE_SIZE)


def noise(seed: int, shape: tuple[int, ...] = FACE) -> GrayImage:
    return np.random.default_rng(seed).integers(0, 256, shape, dtype=np.uint8)


def template(histogram: list[float]) -> Template:
    values = np.array(histogram, dtype=np.float64)
    return np.sqrt(values / values.sum()).astype(np.float32)


histograms = st.lists(st.integers(0, 50), min_size=6, max_size=6).filter(any)


def test_there_is_one_label_for_each_uniform_pattern_and_one_for_the_rest() -> None:
    labels = lbp._uniform_labels()

    assert lbp.LABELS == 59
    assert np.unique(labels).tolist() == list(range(59))
    assert (labels == 58).sum() == 256 - 58
    # Examples of uniform patterns from the paper
    assert all(labels[code] != 58 for code in (0b00000000, 0b00011110, 0b10000011))
    assert labels[0b01010000] == 58


def test_flat_image_has_only_the_all_ones_pattern() -> None:
    # Every neighbour equals the centre, also the interpolated ones, which may have rounding errors
    for value in range(256):
        labels = lbp.lbp_labels(np.full((9, 9), value, dtype=np.uint8))

        assert labels.shape == (5, 5)
        assert np.unique(labels).tolist() == [lbp._LABEL_OF_CODE[0b11111111]]


def test_bright_pixel_gets_the_all_zeros_pattern() -> None:
    image = np.zeros((5, 5), dtype=np.uint8)
    image[2, 2] = 255

    assert lbp.lbp_labels(image).tolist() == [[lbp._LABEL_OF_CODE[0]]]


def test_point_zero_lies_to_the_right_and_points_go_anticlockwise() -> None:
    image = np.zeros((5, 5), dtype=np.uint8)
    image[2, 2] = 100
    image[2, 4] = 200  # right: point 0
    image[0, 2] = 200  # up: point 2

    # The points between them see too little of the bright pixels, so the pattern is not uniform
    assert lbp.lbp_labels(image).tolist() == [[58]]
    image[0, 2] = 0
    assert lbp.lbp_labels(image).tolist() == [[lbp._LABEL_OF_CODE[0b00000001]]]
    image[0, 2], image[2, 4] = 200, 0
    assert lbp.lbp_labels(image).tolist() == [[lbp._LABEL_OF_CODE[0b00000100]]]


@given(seed=st.integers(0, 2**16), gain=st.integers(1, 5), offset=st.integers(0, 50))
def test_labels_do_not_depend_on_brightness_and_contrast(seed: int, gain: int, offset: int) -> None:
    dark = np.random.default_rng(seed).integers(0, 41, (12, 12), dtype=np.uint8)
    bright = (dark * gain + offset).astype(np.uint8)

    np.testing.assert_array_equal(lbp.lbp_labels(dark), lbp.lbp_labels(bright))


@given(hnp.arrays(np.uint8, FACE))
def test_template_has_equal_weight_in_each_window(face: GrayImage) -> None:
    histogram = lbp.lbp_template(face).astype(np.float64) ** 2

    assert histogram.shape == (lbp.TEMPLATE_SIZE,)
    windows = histogram.reshape(lbp.GRID**2, lbp.LABELS).sum(axis=1)
    np.testing.assert_allclose(windows, 1 / lbp.GRID**2, rtol=1e-6)


def test_change_in_one_window_changes_only_its_histogram() -> None:
    face = noise(1)
    changed = face.copy()
    # Inside the window in row 2, column 3, away from its border
    top, left = lbp.RADIUS + 2 * lbp.WINDOW, lbp.RADIUS + 3 * lbp.WINDOW
    changed[top + 5 : top + 10, left + 5 : left + 10] = 0

    difference = lbp.lbp_template(face) != lbp.lbp_template(changed)
    windows = np.flatnonzero(difference.reshape(lbp.GRID**2, lbp.LABELS).any(axis=1))

    assert windows.tolist() == [2 * lbp.GRID + 3]


@pytest.mark.parametrize("distance", [lbp.hellinger_distance, lbp.chi_square_distance])
@given(a=histograms, b=histograms)
def test_distance_is_symmetric_and_zero_for_equal_histograms(
    distance: Callable[[Template, Template], float], a: list[float], b: list[float]
) -> None:
    assert distance(template(a), template(b)) == distance(template(b), template(a))
    assert distance(template(a), template(a)) == 0


def test_distances_of_histograms_without_a_common_bin_are_the_largest() -> None:
    a, b = template([1, 1, 0, 0]), template([0, 0, 3, 1])

    assert lbp.hellinger_distance(a, b) == pytest.approx(1)
    assert lbp.chi_square_distance(a, b) == pytest.approx(2)


def test_distances_match_a_hand_calculation() -> None:
    a, b = template([1, 1]), template([1, 3])

    # (0.5 - 0.25)^2 / 0.75 + (0.5 - 0.75)^2 / 1.25
    assert lbp.chi_square_distance(a, b) == pytest.approx(0.0625 / 0.75 + 0.0625 / 1.25)
    # sqrt(1 - sum(sqrt(a * b)))
    expected = np.sqrt(1 - (np.sqrt(0.5 * 0.25) + np.sqrt(0.5 * 0.75)))
    assert lbp.hellinger_distance(a, b) == pytest.approx(expected, rel=1e-5)


@given(a=histograms, b=histograms)
def test_squared_hellinger_lies_between_a_quarter_and_a_half_of_chi_square(
    a: list[float], b: list[float]
) -> None:
    # Follows from a + b <= (sqrt(a) + sqrt(b))^2 <= 2 (a + b); both are computed differently
    chi_square = lbp.chi_square_distance(template(a), template(b))
    squared = lbp.hellinger_distance(template(a), template(b)) ** 2

    assert chi_square / 4 - 1e-6 <= squared <= chi_square / 2 + 1e-6


def test_crop_scales_the_face_to_the_template_size() -> None:
    image = np.zeros((100, 100, 3), dtype=np.uint8)
    image[20:60, 30:70] = 200

    np.testing.assert_array_equal(lbp.crop_face(image, Face(30, 20, 40, 40)), np.full(FACE, 200))


def test_crop_is_black_outside_the_image() -> None:
    image = np.full((100, 100, 3), 200, dtype=np.uint8)

    crop = lbp.crop_face(image, Face(-50, 0, 100, 100))

    assert crop[:, :60].max() == 0
    assert crop[:, 70:].min() == 200


@pytest.mark.parametrize("face", [Face(200, 0, 10, 10), Face(0, -20, 10, 10), Face(5, 5, 0, 0)])
def test_crop_rejects_a_box_outside_the_image(face: Face) -> None:
    with pytest.raises(ValueError, match="outside the image"):
        lbp.crop_face(np.zeros((100, 100, 3), dtype=np.uint8), face)


def test_invalid_images_are_rejected() -> None:
    with pytest.raises(ValueError, match="gray image of shape"):
        lbp.lbp_template(noise(1, (64, 64)))
    with pytest.raises(ValueError, match="too small"):
        lbp.lbp_labels(noise(1, (4, 20)))
    with pytest.raises(ValueError, match="8-bit"):
        lbp.lbp_labels(np.zeros((9, 9), dtype=np.float64))
