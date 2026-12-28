"""Decode JPEG and PNG images from memory, with a limit on their dimensions."""

from face_analysis.images import BgrImage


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
    ``max_side`` is accepted.
    """
    raise NotImplementedError
