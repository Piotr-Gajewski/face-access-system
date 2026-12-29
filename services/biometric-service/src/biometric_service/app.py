"""FastAPI application of the biometric service.

Run it with ``uvicorn biometric_service.app:create_app --factory``. The settings are environment
variables (``settings.py``); ``BIOMETRIC_MODEL_DIRECTORY`` is required.
"""

import logging
import os
import traceback
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from http import HTTPStatus
from importlib.metadata import version
from typing import Annotated, Any, Literal, Protocol

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from biometric_service.pool import ModelPool, PoolBusyError
from biometric_service.problems import MEDIA_TYPE, Problem, ProblemError, add_problem_handlers
from biometric_service.settings import Settings
from face_analysis.decoding import (
    ImageDimensionsError,
    UndecodableImageError,
    UnsupportedImageError,
    decode_image,
)
from face_analysis.embedding import (
    FaceEmbedder,
    FaceEmbedding,
    FaceTooSmallError,
    NoFaceError,
    SeveralFacesError,
)
from face_analysis.images import BgrImage
from face_analysis.models import SFACE, YUNET, Model

EMBEDDING_SIZE = 128
IMAGE_TYPES = ("image/jpeg", "image/png")
RETRY_AFTER_SECONDS = 1

logger = logging.getLogger(__name__)


class Health(BaseModel):
    """Health status of the service."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: Literal["ok"]


class ModelVersion(BaseModel):
    """The model that produced a result, as named in the model registry."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    version: str


class Detection(BaseModel):
    """How the face was found."""

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    confidence: float = Field(ge=0, le=1, description="Score of the detector for this face.")
    model: ModelVersion


class Recognition(BaseModel):
    """What produced the embedding."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    model: ModelVersion


class Embedding(BaseModel):
    """The embedding of the main face. Compare embeddings of one model by cosine distance."""

    # A validation error would otherwise print a part of the vector
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    embedding: list[float] = Field(
        min_length=EMBEDDING_SIZE,
        max_length=EMBEDDING_SIZE,
        repr=False,
        description="Vector of length 1.",
    )
    detection: Detection
    recognition: Recognition


class Embedder(Protocol):
    """What the endpoint needs from ``face_analysis.embedding.FaceEmbedder``."""

    def embed(self, image: BgrImage) -> FaceEmbedding: ...


class BiometricApp(FastAPI):
    """FastAPI writes error models as ``application/json``; ours are Problem Details."""

    def openapi(self) -> dict[str, Any]:
        document = super().openapi()
        for path in document["paths"].values():
            for operation in path.values():
                for status, response in operation["responses"].items():
                    content = response.get("content", {})
                    if status >= "400" and "application/json" in content:
                        content[MEDIA_TYPE] = content.pop("application/json")
        return document


# The names are the last part of ``type`` (problems.TYPE_PREFIX)
_EMBEDDING_PROBLEMS: dict[int | str, dict[str, Any]] = {
    400: {"model": Problem, "description": "`undecodable-image`: the image is damaged."},
    413: {"model": Problem, "description": "`request-too-large`: the body is over the limit."},
    415: {
        "model": Problem,
        "description": (
            "`unsupported-image`: the content type or the content is neither JPEG nor PNG."
        ),
    },
    422: {
        "model": Problem,
        "description": (
            "`no-face`: no face was found. "
            "`several-faces`: more than one face could be the person; much smaller faces in the "
            "background do not count. "
            "`face-too-small`: the face is below the minimum size. "
            "`image-dimensions`: a side of the image is over the limit. "
            "`invalid-request`: a parameter is missing or invalid."
        ),
    },
    500: {"model": Problem, "description": "`about:blank`: unexpected error."},
    503: {
        "model": Problem,
        "description": (
            "`overloaded`: too many requests are waiting, or no model became free in time. "
            "The same request may be sent again after `Retry-After`."
        ),
        "headers": {
            "Retry-After": {
                "description": "Seconds to wait before the next attempt.",
                "required": True,
                "schema": {"type": "integer", "minimum": 1},
            }
        },
    },
}


def load_face_embedder(settings: Settings) -> Embedder:
    """Load YuNet and SFace from the model directory."""
    return FaceEmbedder.load(
        settings.model_directory,
        min_face_size=settings.min_face_size,
        background_ratio=settings.background_face_ratio,
    )


def create_app(
    settings: Settings | None = None,
    load_embedder: Callable[[Settings], Embedder] = load_face_embedder,
) -> FastAPI:
    """Build the application.

    At start, not here, missing settings are read from the environment and ``load_embedder`` is
    called ``model_pool_size`` times, once for each place in the pool. So the contract can be
    rendered without weights, while the service does not start without them. Calls of one embedder
    never overlap.

    ``POST /embeddings`` admits at most ``model_pool_size + max_waiting_requests`` requests at
    once. A request takes its place before its body is read and keeps it until it is handled,
    also when it fails or the client disconnects. Two situations give the same 503 ``overloaded``
    with ``Retry-After``: no place is left, which is answered at once and without reading the
    body, or no embedder becomes free within ``max_model_wait_seconds``, counted from the end of
    reading the body.

    When several errors apply, the first of these is the answer:

    1. 422 ``invalid-request``: a parameter
    2. 415 ``unsupported-image``: the Content-Type header
    3. 413 ``request-too-large``: the Content-Length header
    4. 503 ``overloaded``: no place is left
    5. 413 ``request-too-large``: the bytes that were read
    6. 503 ``overloaded``: no embedder became free in time
    7. errors of the image and the face

    The interactive documentation and the live OpenAPI endpoint are off: the service is reachable
    only from access-service, and the contract is the stored ``openapi.json``.
    """

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        loaded = settings or Settings.from_environment(os.environ)
        app.state.settings = loaded
        app.state.pool = ModelPool(
            [load_embedder(loaded) for _ in range(loaded.model_pool_size)],
            max_waiting=loaded.max_waiting_requests,
            max_wait_seconds=loaded.max_model_wait_seconds,
        )
        yield

    app = BiometricApp(
        title="biometric-service",
        version=version("biometric-service"),
        summary="Face analysis for the access control system.",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    add_problem_handlers(app)

    # operationId becomes the method name in clients generated from the contract
    @app.get("/health", tags=["health"], operation_id="getHealth")
    def health() -> Health:
        """Report that the process is up and serving requests."""
        return Health(status="ok")

    @app.post(
        "/embeddings",
        tags=["recognition"],
        operation_id="createEmbedding",
        responses=_EMBEDDING_PROBLEMS,
        openapi_extra={
            "requestBody": {
                "required": True,
                "description": "The bytes of one image.",
                "content": {
                    media_type: {"schema": {"type": "string", "format": "binary"}}
                    for media_type in IMAGE_TYPES
                },
            }
        },
    )
    async def create_embedding(
        request: Request,
        variant: Annotated[
            Literal["S"], Query(description="Recognition variant: S is YuNet with SFace.")
        ],
    ) -> Embedding:
        """Return the face embedding of the main face in one image.

        The image is processed in memory and not kept.
        """
        limits: Settings = app.state.settings
        _require_image_type(request)
        _require_declared_size(request, limits.max_request_bytes)
        pool: ModelPool[Embedder] = app.state.pool
        try:
            with pool.admit():
                content = await _read_body(request, limits.max_request_bytes)
                # Decoding needs a model too, so waiting requests hold only the compressed image
                result = await pool.run(
                    lambda embedder: _analyse(embedder, content, limits.max_image_side)
                )
        except PoolBusyError:
            raise _overloaded() from None
        return Embedding(
            embedding=result.template.tolist(),
            detection=Detection(confidence=result.confidence, model=_model_version(YUNET)),
            recognition=Recognition(model=_model_version(SFACE)),
        )

    return app


def _model_version(model: Model) -> ModelVersion:
    return ModelVersion(name=model.name, version=model.version)


def _require_image_type(request: Request) -> None:
    media_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if media_type not in IMAGE_TYPES:
        raise _unsupported(f"the content type must be one of: {', '.join(IMAGE_TYPES)}")


def _require_declared_size(request: Request, limit: int) -> None:
    declared = request.headers.get("content-length", "")
    if declared.isdecimal() and int(declared) > limit:
        raise _too_large(limit)


async def _read_body(request: Request, limit: int) -> bytes:
    """Read the body into memory and stop as soon as it is over the limit.

    The bytes are counted, because the Content-Length header may be absent.
    """
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            raise _too_large(limit)
        body += chunk
    return bytes(body)


def _too_large(limit: int) -> ProblemError:
    return ProblemError(
        HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
        "request-too-large",
        "Request too large",
        f"the limit is {limit} bytes",
    )


def _overloaded() -> ProblemError:
    return ProblemError(
        HTTPStatus.SERVICE_UNAVAILABLE,
        "overloaded",
        "Service overloaded",
        "too many requests at once",
        headers={"Retry-After": str(RETRY_AFTER_SECONDS)},
    )


def _unsupported(detail: str) -> ProblemError:
    return ProblemError(
        HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "unsupported-image", "Unsupported image", detail
    )


def _unprocessable(name: str, title: str, error: Exception) -> ProblemError:
    return ProblemError(HTTPStatus.UNPROCESSABLE_ENTITY, name, title, str(error))


def _analyse(embedder: Embedder, content: bytes, max_side: int) -> FaceEmbedding:
    """Decode and embed; translate the errors of face-analysis into Problem Details."""
    try:
        return embedder.embed(decode_image(content, max_side=max_side))
    except UnsupportedImageError as error:
        raise _unsupported(str(error)) from None
    except UndecodableImageError as error:
        raise ProblemError(
            HTTPStatus.BAD_REQUEST, "undecodable-image", "Undecodable image", str(error)
        ) from None
    except ImageDimensionsError as error:
        raise _unprocessable("image-dimensions", "Image too large", error) from None
    except NoFaceError as error:
        raise _unprocessable("no-face", "No face", error) from None
    except SeveralFacesError as error:
        raise _unprocessable("several-faces", "Several faces", error) from None
    except FaceTooSmallError as error:
        raise _unprocessable("face-too-small", "Face too small", error) from None
    except Exception as error:  # noqa: BLE001 - whatever it is, its message must not be logged
        # The place and the kind of error, but not its message, which might hold biometric data
        frames = traceback.extract_tb(error.__traceback__)
        logger.error(
            "analysis failed with %s at %s",
            type(error).__name__,
            " > ".join(f"{frame.filename}:{frame.lineno}" for frame in frames),
        )
        raise HTTPException(HTTPStatus.INTERNAL_SERVER_ERROR) from None
