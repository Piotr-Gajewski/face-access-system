"""Types shared by detection and recognition."""

from collections.abc import Sequence

import numpy as np
import numpy.typing as npt

# 8-bit colour image in OpenCV's channel order: height x width x (blue, green, red)
type BgrImage = npt.NDArray[np.uint8]
type GrayImage = npt.NDArray[np.uint8]
type Landmarks = npt.NDArray[np.float32]
type Template = npt.NDArray[np.float32]


def require_bgr(image: npt.NDArray[np.generic]) -> None:
    """Raise ``ValueError`` unless the array is a non-empty 8-bit BGR image."""
    _require(image, "a BGR image", ndim=3)
    if image.shape[2] != 3:
        raise ValueError(f"expected a BGR image with 3 channels, got {image.shape[2]}")


def require_gray(image: npt.NDArray[np.generic], shape: Sequence[int] | None = None) -> None:
    """Raise ``ValueError`` unless the array is a non-empty 8-bit gray image (of ``shape``)."""
    _require(image, "a gray image", ndim=2)
    if shape is not None and image.shape != tuple(shape):
        raise ValueError(f"expected a gray image of shape {tuple(shape)}, got {image.shape}")


def _require(image: npt.NDArray[np.generic], what: str, *, ndim: int) -> None:
    if image.dtype != np.uint8 or image.ndim != ndim or image.size == 0:
        raise ValueError(f"expected {what} of 8-bit values, got {image.dtype} {image.shape}")
