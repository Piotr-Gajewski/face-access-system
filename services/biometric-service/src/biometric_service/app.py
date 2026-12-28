"""FastAPI application of the biometric service.

Run it with ``uvicorn biometric_service.app:create_app --factory``. The settings are environment
variables (``settings.py``); ``BIOMETRIC_MODEL_DIRECTORY`` is required.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.metadata import version
from typing import Annotated, Any, Literal, Protocol

from fastapi import FastAPI, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from biometric_service.problems import MEDIA_TYPE, Problem
from biometric_service.settings import Settings
from face_analysis.embedding import FaceEmbedding
from face_analysis.images import BgrImage

EMBEDDING_SIZE = 128
IMAGE_TYPES = ("image/jpeg", "image/png")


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

    model_config = ConfigDict(frozen=True, extra="forbid")

    confidence: float = Field(ge=0, le=1, description="Score of the detector for this face.")
    model: ModelVersion


class Recognition(BaseModel):
    """What produced the embedding."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    model: ModelVersion


class Embedding(BaseModel):
    """The embedding of the main face. Compare embeddings of one model by cosine distance."""

    model_config = ConfigDict(frozen=True, extra="forbid")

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
}


def create_app(settings: Settings | None = None, embedder: Embedder | None = None) -> FastAPI:
    """Build the application.

    At start, not here, missing arguments are filled in: settings from the environment, the
    embedder from the model directory. So the contract can be rendered without weights, while the
    service does not start without them. Calls of the embedder never overlap.

    The interactive documentation and the live OpenAPI endpoint are off: the service is reachable
    only from access-service, and the contract is the stored ``openapi.json``.
    """

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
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
        raise NotImplementedError

    return app
