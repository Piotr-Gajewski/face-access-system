"""Decode JPEG and PNG images from memory, with a limit on their dimensions."""

import struct

import cv2
import numpy as np

from face_analysis.images import BgrImage

_PNG = b"\x89PNG\r\n\x1a\n"
_JPEG = b"\xff\xd8\xff"
# Start of frame: the JPEG segments that hold the dimensions. C4, C8 and CC mean something else.
_JPEG_FRAMES = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
_JPEG_SCAN = 0xDA
_JPEG_END = 0xD9
# Markers without a length: TEM and the restart markers
_JPEG_STANDALONE = frozenset({0x01, *range(0xD0, 0xD8)})


class ImageError(Exception):
    """The bytes cannot be used as an image. The message never contains any of them."""


class UnsupportedImageError(ImageError):
    """The bytes do not start like a JPEG or a PNG file."""


class UndecodableImageError(ImageError):
    """The bytes start like a JPEG or a PNG file, but cannot be decoded."""


class ImageDimensionsError(ImageError):
    """The image is wider or higher than the limit."""


def decode_image(content: bytes, *, max_side: int) -> BgrImage:
    """Decode a JPEG or PNG file into an 8-bit BGR image.

    The format is recognised by the first bytes. The width and height are read from the header
    before any pixel is decoded, so a small file cannot unpack into a huge image. An image with a
    side longer than ``max_side`` pixels raises ``ImageDimensionsError``; one of exactly
    ``max_side`` is accepted. The EXIF orientation is applied, as in ``cv2.imread``,
    which the experiments use.
    """
    _check_dimensions(*_dimensions(content), max_side)
    try:
        decoded = cv2.imdecode(np.frombuffer(content, dtype=np.uint8), cv2.IMREAD_COLOR)
    except cv2.error:
        # Without the cause: its message is OpenCV's, not ours
        raise UndecodableImageError("the image cannot be decoded") from None
    if decoded is None:
        raise UndecodableImageError("the image cannot be decoded")
    image = np.asarray(decoded, dtype=np.uint8)
    # The decoder has the last word, in case it reads the header differently
    _check_dimensions(image.shape[1], image.shape[0], max_side)
    return image


def _check_dimensions(width: int, height: int, max_side: int) -> None:
    if max(width, height) > max_side:
        raise ImageDimensionsError(f"the image is {width} x {height}, the limit is {max_side}")


def _dimensions(content: bytes) -> tuple[int, int]:
    """Return the width and height from the header."""
    if content.startswith(_PNG):
        width, height = _png_dimensions(content)
    elif content.startswith(_JPEG):
        width, height = _jpeg_dimensions(content)
    else:
        raise UnsupportedImageError("the image is neither JPEG nor PNG")
    if width == 0 or height == 0:
        raise UndecodableImageError("the header gives no dimensions")
    return width, height


def _png_dimensions(content: bytes) -> tuple[int, int]:
    # The first chunk is always IHDR: length, name, width, height
    if len(content) < 24 or content[12:16] != b"IHDR":
        raise UndecodableImageError("the PNG header is damaged")
    width, height = struct.unpack_from(">II", content, 16)
    return width, height


def _jpeg_dimensions(content: bytes) -> tuple[int, int]:
    """Walk over the segments up to the start of frame."""
    position = 2
    while position + 4 <= len(content) and content[position] == 0xFF:
        marker = content[position + 1]
        if marker == 0xFF:  # padding before a marker
            position += 1
        elif marker in _JPEG_STANDALONE:
            position += 2
        elif marker in (_JPEG_SCAN, _JPEG_END):
            break
        elif marker in _JPEG_FRAMES:
            # Marker, length, precision, then height before width
            if position + 9 > len(content):
                break
            height, width = struct.unpack_from(">HH", content, position + 5)
            return width, height
        else:
            (length,) = struct.unpack_from(">H", content, position + 2)
            position += 2 + length
    raise UndecodableImageError("the JPEG header is damaged")
