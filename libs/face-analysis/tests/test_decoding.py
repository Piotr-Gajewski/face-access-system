"""Decoding of uploaded images: formats, the limit on dimensions and errors without the bytes."""

import struct
import traceback
import zlib
from typing import Any

import cv2
import numpy as np
import numpy.typing as npt
import pytest

from face_analysis.decoding import (
    ImageDimensionsError,
    ImageError,
    UndecodableImageError,
    UnsupportedImageError,
    decode_image,
)
from face_analysis.images import BgrImage

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
# Unlikely to occur by chance in a message; shows up if the input is echoed
MARKER = b"QZXJ-marker-of-the-input-QZXJ"


def noise(height: int, width: int, seed: int = 0) -> BgrImage:
    image: BgrImage = np.random.default_rng(seed).integers(
        0, 256, (height, width, 3), dtype=np.uint8
    )
    return image


def encode(extension: str, image: npt.NDArray[np.integer[Any]]) -> bytes:
    encoded, buffer = cv2.imencode(extension, image)
    assert encoded
    return buffer.tobytes()


def png_with_header_size(width: int, height: int) -> bytes:
    """A small PNG whose header claims another size; its pixel data is that of a 2 x 2 image."""
    content = bytearray(encode(".png", noise(2, 2)))
    ihdr = 8 + 4  # signature, then the length of the IHDR chunk
    content[ihdr + 4 : ihdr + 12] = struct.pack(">II", width, height)
    chunk = bytes(content[ihdr : ihdr + 4 + 13])  # type and data
    content[ihdr + 17 : ihdr + 21] = struct.pack(">I", zlib.crc32(chunk))
    return bytes(content)


def jpeg_with_header_size(width: int, height: int) -> bytes:
    """A small JPEG whose frame header (SOF) claims another size."""
    content = bytearray(encode(".jpg", noise(8, 8)))
    position = 2  # after the start of image marker
    while True:
        marker = content[position + 1]
        length = struct.unpack(">H", content[position + 2 : position + 4])[0]
        if 0xC0 <= marker <= 0xC2:
            # length, precision, then height and width
            content[position + 5 : position + 9] = struct.pack(">HH", height, width)
            return bytes(content)
        position += 2 + length


def message_of(error: BaseException) -> str:
    """Everything a log of the error could show, including chained exceptions."""
    return "".join(traceback.format_exception(error)) + repr(error)


def test_png_is_decoded_exactly() -> None:
    image = noise(30, 40)

    decoded = decode_image(encode(".png", image), max_side=100)

    assert decoded.dtype == np.uint8
    assert decoded.shape == (30, 40, 3)
    assert np.array_equal(decoded, image)


def test_jpeg_is_decoded_in_bgr_order() -> None:
    image = np.zeros((32, 48, 3), dtype=np.uint8)
    image[:, :, 2] = 200  # red

    decoded = decode_image(encode(".jpg", image), max_side=100)

    assert decoded.dtype == np.uint8
    assert decoded.shape == (32, 48, 3)
    assert np.abs(decoded.astype(int) - image.astype(int)).max() <= 8


@pytest.mark.parametrize("extension", [".png", ".jpg"])
def test_gray_image_becomes_three_channels(extension: str) -> None:
    gray = np.full((20, 30), 120, dtype=np.uint8)

    decoded = decode_image(encode(extension, gray), max_side=100)

    assert decoded.dtype == np.uint8
    assert decoded.shape == (20, 30, 3)
    assert np.abs(decoded.astype(int) - 120).max() <= 2


def test_png_with_alpha_becomes_three_channels() -> None:
    image = np.zeros((20, 30, 4), dtype=np.uint8)
    image[:, :, :3] = (10, 20, 30)
    image[:, :, 3] = 255

    decoded = decode_image(encode(".png", image), max_side=100)

    assert decoded.shape == (20, 30, 3)
    assert decoded[0, 0].tolist() == [10, 20, 30]


def test_png_with_16_bits_becomes_8_bits() -> None:
    image = np.zeros((20, 30, 3), dtype=np.uint16)
    image[:10] = 65535

    decoded = decode_image(encode(".png", image), max_side=100)

    assert decoded.dtype == np.uint8
    assert decoded.shape == (20, 30, 3)
    assert decoded[0, 0].tolist() == [255, 255, 255]
    assert decoded[-1, -1].tolist() == [0, 0, 0]


@pytest.mark.parametrize("extension", [".png", ".jpg"])
@pytest.mark.parametrize(("height", "width"), [(64, 10), (10, 64), (64, 64)])
def test_side_of_exactly_the_limit_is_accepted(extension: str, height: int, width: int) -> None:
    decoded = decode_image(encode(extension, noise(height, width)), max_side=64)

    assert decoded.shape == (height, width, 3)


@pytest.mark.parametrize("extension", [".png", ".jpg"])
@pytest.mark.parametrize(("height", "width"), [(65, 10), (10, 65), (65, 65)])
def test_side_over_the_limit_is_rejected(extension: str, height: int, width: int) -> None:
    with pytest.raises(ImageDimensionsError):
        decode_image(encode(extension, noise(height, width)), max_side=64)


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(png_with_header_size(100_000, 100_000), id="png"),
        pytest.param(jpeg_with_header_size(60_000, 60_000), id="jpeg"),
    ],
)
def test_dimensions_are_checked_before_the_pixels_are_decoded(content: bytes) -> None:
    # The pixel data does not match the header, so decoding it first would give another error
    with pytest.raises(ImageDimensionsError):
        decode_image(content, max_side=1920)


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(b"", id="empty"),
        pytest.param(b"GIF89a" + MARKER, id="gif"),
        pytest.param(b"%PDF-1.7\n" + MARKER, id="pdf"),
        pytest.param(MARKER, id="text"),
        pytest.param(encode(".bmp", noise(20, 30)), id="bmp"),
        pytest.param(encode(".tiff", noise(20, 30)), id="tiff"),
        pytest.param(encode(".webp", noise(20, 30)), id="webp"),
        pytest.param(encode(".ppm", noise(20, 30)), id="ppm"),
    ],
)
def test_other_formats_are_unsupported_even_when_opencv_could_read_them(content: bytes) -> None:
    with pytest.raises(UnsupportedImageError):
        decode_image(content, max_side=1920)


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(PNG_SIGNATURE + MARKER * 4, id="png-signature-then-junk"),
        pytest.param(PNG_SIGNATURE, id="png-signature-only"),
        pytest.param(b"\xff\xd8\xff\xe0" + MARKER * 4, id="jpeg-start-then-junk"),
        pytest.param(encode(".png", noise(30, 40))[:200], id="truncated-png"),
    ],
)
def test_damaged_jpeg_or_png_is_undecodable(content: bytes) -> None:
    with pytest.raises(UndecodableImageError):
        decode_image(content, max_side=1920)


@pytest.mark.parametrize(
    "content",
    [
        MARKER,
        PNG_SIGNATURE + MARKER * 4,
        b"\xff\xd8\xff\xe0" + MARKER * 4,
    ],
)
def test_error_messages_contain_none_of_the_bytes(content: bytes) -> None:
    with pytest.raises(ImageError) as caught:
        decode_image(content, max_side=1920)

    message = message_of(caught.value)
    assert MARKER.decode() not in message
    assert MARKER.hex() not in message
    assert repr(MARKER)[2:-1] not in message


def test_dimension_error_contains_none_of_the_bytes() -> None:
    content = encode(".png", noise(65, 10))

    with pytest.raises(ImageDimensionsError) as caught:
        decode_image(content, max_side=64)

    message = message_of(caught.value)
    tail = content[-24:]
    assert repr(tail)[2:-1] not in message
    assert tail.hex() not in message


def test_every_image_error_is_an_image_error() -> None:
    for error in (UnsupportedImageError, UndecodableImageError, ImageDimensionsError):
        assert issubclass(error, ImageError)
