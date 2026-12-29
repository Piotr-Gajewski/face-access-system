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
    # How many images are analysed at once; each place in the pool has its own YuNet and SFace
    model_pool_size: int = Field(default=2, ge=1)
    # Requests admitted beyond the pool size; 0 means that no request waits for a model
    max_waiting_requests: int = Field(default=4, ge=0)
    # From the end of reading the body until a model is free
    max_model_wait_seconds: float = Field(default=2, gt=0, allow_inf_nan=False)

    @classmethod
    def from_environment(cls, environment: Mapping[str, str]) -> Self:
        """Read the settings; raise ``ValueError`` if one is missing or invalid."""
        names = {field: f"BIOMETRIC_{field.upper()}" for field in cls.model_fields}
        values = {field: environment[name] for field, name in names.items() if name in environment}
        # An empty path would be the working directory
        if not values.get("model_directory"):
            raise ValueError(f"{names['model_directory']} is not set")
        return cls.model_validate(values)
