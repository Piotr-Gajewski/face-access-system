"""FastAPI application of the biometric service.

Run it with ``uvicorn biometric_service.app:create_app --factory``.
"""

from importlib.metadata import version
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict


class Health(BaseModel):
    """Health status of the service."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: Literal["ok"]


def create_app() -> FastAPI:
    """Build the application.

    The interactive documentation and the live OpenAPI endpoint are off: the service is reachable
    only from access-service, and the contract is the stored ``openapi.json``.
    """
    app = FastAPI(
        title="biometric-service",
        version=version("biometric-service"),
        summary="Face analysis for the access control system.",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    # operationId becomes the method name in clients generated from the contract
    @app.get("/health", tags=["health"], operation_id="getHealth")
    def health() -> Health:
        """Report that the process is up and serving requests."""
        return Health(status="ok")

    return app
