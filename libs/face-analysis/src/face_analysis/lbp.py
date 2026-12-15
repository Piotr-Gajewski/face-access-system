"""Variant K: face template from local binary patterns (LBP), without a neural network.

Follows Ahonen, Hadid and Pietikainen, "Face Recognition with Local Binary Patterns" (ECCV 2004):
uniform patterns of 8 points on a circle of radius 2, one 59-bin histogram in each window of a
7 x 7 grid. Differences: the face is a square, because the Haar detector returns squares (the paper
uses 130 x 150 pixels), and windows are not weighted.
"""

import cv2
import numpy as np
import numpy.typing as npt

from face_analysis.detection import Face
from face_analysis.images import BgrImage, GrayImage, Template, require_bgr, require_gray

RADIUS = 2
POINTS = 8
GRID = 7
WINDOW = 18
# The border of RADIUS pixels has no complete neighbourhood, so the codes cover GRID * WINDOW pixels
FACE_SIZE = GRID * WINDOW + 2 * RADIUS
LABELS = POINTS * (POINTS - 1) + 3
TEMPLATE_SIZE = GRID * GRID * LABELS

# Interpolated values that are equal in exact arithmetic may differ by a rounding error
_TOLERANCE = 1e-6


def _uniform_labels() -> npt.NDArray[np.intp]:
    """Map each code to a label: one per uniform pattern, and one for all other patterns.

    A pattern is uniform if it has at most two changes between 0 and 1 around the circle.
    """
    labels = np.full(2**POINTS, LABELS - 1, dtype=np.intp)
    uniform = [
        code
        for code in range(2**POINTS)
        if (code ^ ((code >> 1) | ((code & 1) << (POINTS - 1)))).bit_count() <= 2
    ]
    labels[uniform] = np.arange(len(uniform))
    return labels


_LABEL_OF_CODE = _uniform_labels()


def crop_face(image: BgrImage, face: Face) -> GrayImage:
    """Cut the face out, in gray and scaled to ``FACE_SIZE``; outside the image it is black."""
    require_bgr(image)
    x, y = round(face.x), round(face.y)
    width, height = round(face.width), round(face.height)
    left, top = max(x, 0), max(y, 0)
    right, bottom = min(x + width, image.shape[1]), min(y + height, image.shape[0])
    if left >= right or top >= bottom:
        raise ValueError("the face box lies outside the image")
    gray = np.zeros((height, width), dtype=np.uint8)
    gray[top - y : bottom - y, left - x : right - x] = cv2.cvtColor(
        image[top:bottom, left:right], cv2.COLOR_BGR2GRAY
    )
    resized = cv2.resize(gray, (FACE_SIZE, FACE_SIZE), interpolation=cv2.INTER_LINEAR)
    return np.asarray(resized, dtype=np.uint8)


def lbp_labels(gray: GrayImage) -> npt.NDArray[np.intp]:
    """Label each pixel that has a complete neighbourhood with its uniform pattern."""
    require_gray(gray)
    if min(gray.shape) <= 2 * RADIUS:
        raise ValueError(f"the image is too small for radius {RADIUS}: {gray.shape}")
    pixels = gray.astype(np.float64)
    height, width = gray.shape[0] - 2 * RADIUS, gray.shape[1] - 2 * RADIUS
    center = pixels[RADIUS : RADIUS + height, RADIUS : RADIUS + width]
    codes = np.zeros((height, width), dtype=np.intp)
    for point in range(POINTS):
        angle = 2 * np.pi * point / POINTS
        # Rounding puts the points on the axes exactly on a pixel
        dy = round(-RADIUS * float(np.sin(angle)), 9)
        dx = round(RADIUS * float(np.cos(angle)), 9)
        y0, x0 = int(np.floor(dy)), int(np.floor(dx))
        fy, fx = dy - y0, dx - x0
        value = np.zeros((height, width))
        for oy, ox, weight in (
            (y0, x0, (1 - fy) * (1 - fx)),
            (y0, x0 + 1, (1 - fy) * fx),
            (y0 + 1, x0, fy * (1 - fx)),
            (y0 + 1, x0 + 1, fy * fx),
        ):
            if weight > 0:
                top, left = RADIUS + oy, RADIUS + ox
                value += weight * pixels[top : top + height, left : left + width]
        codes |= (value >= center - _TOLERANCE).astype(np.intp) << point
    return _LABEL_OF_CODE[codes]


def lbp_template(face: GrayImage) -> Template:
    """Return the template of a face cut out by ``crop_face``.

    The template is the element-wise square root of the concatenated window histograms, scaled to
    sum to 1. Its Euclidean distance is then the Hellinger distance of the histograms (times the
    square root of 2), which pgvector can compute; it has no chi-square distance.
    """
    require_gray(face, (FACE_SIZE, FACE_SIZE))
    labels = lbp_labels(face)
    window = np.arange(GRID * WINDOW) // WINDOW
    bins = (window[:, None] * GRID + window[None, :]) * LABELS + labels
    counts = np.bincount(bins.ravel(), minlength=TEMPLATE_SIZE)
    return np.sqrt(counts / labels.size).astype(np.float32)


def hellinger_distance(a: Template, b: Template) -> float:
    """Hellinger distance of the two histograms, from 0 (equal) to 1 (no common bin)."""
    return float(np.linalg.norm(a.astype(np.float64) - b.astype(np.float64)) / np.sqrt(2))


def chi_square_distance(a: Template, b: Template) -> float:
    """Chi-square statistic of the two histograms, sum of (a - b)^2 / (a + b), from 0 to 2."""
    p, q = a.astype(np.float64) ** 2, b.astype(np.float64) ** 2
    total = p + q
    used = total > 0
    return float(np.sum((p[used] - q[used]) ** 2 / total[used]))
