"""Settings read from environment variables."""

from pathlib import Path

import pytest

from biometric_service.settings import Settings

REQUIRED = {"BIOMETRIC_MODEL_DIRECTORY": "/models"}


def test_only_the_model_directory_is_required() -> None:
    settings = Settings.from_environment(REQUIRED)

    assert settings == Settings(
        model_directory=Path("/models"),
        max_request_bytes=5 * 1024 * 1024,
        max_image_side=1920,
        min_face_size=60,
        background_face_ratio=0.5,
        model_pool_size=2,
        max_waiting_requests=4,
        max_model_wait_seconds=2,
    )


def test_every_setting_is_read_from_its_variable() -> None:
    settings = Settings.from_environment(
        {
            "BIOMETRIC_MODEL_DIRECTORY": "/opt/models",
            "BIOMETRIC_MAX_REQUEST_BYTES": "1000",
            "BIOMETRIC_MAX_IMAGE_SIDE": "640",
            "BIOMETRIC_MIN_FACE_SIZE": "32.5",
            "BIOMETRIC_BACKGROUND_FACE_RATIO": "0.25",
            "BIOMETRIC_MODEL_POOL_SIZE": "3",
            "BIOMETRIC_MAX_WAITING_REQUESTS": "7",
            "BIOMETRIC_MAX_MODEL_WAIT_SECONDS": "1.5",
        }
    )

    assert settings.model_directory == Path("/opt/models")
    assert settings.max_request_bytes == 1000
    assert settings.max_image_side == 640
    assert settings.min_face_size == 32.5
    assert settings.background_face_ratio == 0.25
    assert settings.model_pool_size == 3
    assert settings.max_waiting_requests == 7
    assert settings.max_model_wait_seconds == 1.5


def test_other_variables_are_ignored() -> None:
    settings = Settings.from_environment(
        {
            **REQUIRED,
            "PATH": "/usr/bin",
            "HOME": "/home/user",
            "MAX_REQUEST_BYTES": "1",
            "OTHER_MODEL_DIRECTORY": "/elsewhere",
        }
    )

    assert settings == Settings(model_directory=Path("/models"))


def test_missing_model_directory_is_an_error() -> None:
    with pytest.raises(ValueError, match=r"(?i)model_directory"):
        Settings.from_environment({"BIOMETRIC_MAX_IMAGE_SIDE": "640"})


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("BIOMETRIC_MAX_REQUEST_BYTES", "0"),
        ("BIOMETRIC_MAX_REQUEST_BYTES", "-1"),
        ("BIOMETRIC_MAX_REQUEST_BYTES", "five"),
        ("BIOMETRIC_MAX_REQUEST_BYTES", "1.5"),
        ("BIOMETRIC_MAX_IMAGE_SIDE", "0"),
        ("BIOMETRIC_MAX_IMAGE_SIDE", ""),
        ("BIOMETRIC_MIN_FACE_SIZE", "0"),
        ("BIOMETRIC_MIN_FACE_SIZE", "nan"),
        ("BIOMETRIC_MIN_FACE_SIZE", "inf"),
        ("BIOMETRIC_BACKGROUND_FACE_RATIO", "0"),
        ("BIOMETRIC_BACKGROUND_FACE_RATIO", "1.01"),
        ("BIOMETRIC_MODEL_POOL_SIZE", "0"),
        ("BIOMETRIC_MODEL_POOL_SIZE", "-1"),
        ("BIOMETRIC_MODEL_POOL_SIZE", "1.5"),
        ("BIOMETRIC_MODEL_POOL_SIZE", ""),
        ("BIOMETRIC_MAX_WAITING_REQUESTS", "-1"),
        ("BIOMETRIC_MAX_WAITING_REQUESTS", "0.5"),
        ("BIOMETRIC_MAX_WAITING_REQUESTS", ""),
        ("BIOMETRIC_MAX_MODEL_WAIT_SECONDS", "0"),
        ("BIOMETRIC_MAX_MODEL_WAIT_SECONDS", "-0.1"),
        ("BIOMETRIC_MAX_MODEL_WAIT_SECONDS", "nan"),
        ("BIOMETRIC_MAX_MODEL_WAIT_SECONDS", "inf"),
        ("BIOMETRIC_MAX_MODEL_WAIT_SECONDS", "soon"),
        ("BIOMETRIC_MAX_MODEL_WAIT_SECONDS", ""),
    ],
)
def test_invalid_value_is_an_error(name: str, value: str) -> None:
    with pytest.raises(ValueError):  # noqa: PT011 - the docstring names only ValueError
        Settings.from_environment({**REQUIRED, name: value})


@pytest.mark.parametrize(
    ("name", "value", "field", "expected"),
    [
        ("BIOMETRIC_MAX_REQUEST_BYTES", "1", "max_request_bytes", 1),
        ("BIOMETRIC_MAX_IMAGE_SIDE", "1", "max_image_side", 1),
        ("BIOMETRIC_BACKGROUND_FACE_RATIO", "1", "background_face_ratio", 1.0),
        ("BIOMETRIC_MODEL_POOL_SIZE", "1", "model_pool_size", 1),
        ("BIOMETRIC_MAX_WAITING_REQUESTS", "0", "max_waiting_requests", 0),
        ("BIOMETRIC_MAX_MODEL_WAIT_SECONDS", "0.001", "max_model_wait_seconds", 0.001),
    ],
)
def test_smallest_and_largest_allowed_values_are_accepted(
    name: str, value: str, field: str, expected: float
) -> None:
    settings = Settings.from_environment({**REQUIRED, name: value})

    assert getattr(settings, field) == expected
