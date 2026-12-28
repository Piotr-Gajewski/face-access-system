"""Settings of the service, read from environment variables."""

from collections.abc import Mapping
from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, Field


class Settings(BaseModel):
    """Each field is read from ``BIOMETRIC_`` plus its name in upper case.

    The limits are working values, not measured ones; they are checked with the door reader.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    # The directory with the YuNet and SFace weights (docs/models/README.md)
    model_directory: Path
    max_request_bytes: int = Field(default=5 * 1024 * 1024, gt=0)
    # Longer side of the image, in pixels
    max_image_side: int = Field(default=1920, gt=0)
    # Shorter side of the face box, in pixels of the image that was sent
    min_face_size: float = Field(default=60, gt=0, allow_inf_nan=False)
    # A face smaller than this part of the largest face is background and is ignored
    background_face_ratio: float = Field(default=0.5, gt=0, le=1)

    @classmethod
    def from_environment(cls, environment: Mapping[str, str]) -> Self:
        """Read the settings; raise ``ValueError`` if one is missing or invalid."""
        raise NotImplementedError
