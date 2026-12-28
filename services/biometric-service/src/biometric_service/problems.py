"""Errors as Problem Details (RFC 9457).

No error repeats anything from the request, because the request holds a face.
"""

from http import HTTPStatus

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field

MEDIA_TYPE = "application/problem+json"
TYPE_PREFIX = "urn:face-access-system:biometric-service:"


class Problem(BaseModel):
    """Problem Details of an error (RFC 9457)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    type: str = Field(description="Identifies the kind of error; clients decide by this value.")
    title: str = Field(description="The kind of error in words.")
    status: int = Field(description="The HTTP status code.")
    detail: str | None = Field(default=None, description="What was wrong with this request.")


class ProblemError(Exception):
    """An error that is answered with Problem Details of type ``TYPE_PREFIX + name``."""

    def __init__(
        self, status: HTTPStatus, name: str, title: str, detail: str | None = None
    ) -> None:
        super().__init__(title)
        self.problem = Problem(
            type=TYPE_PREFIX + name, title=title, status=int(status), detail=detail
        )


def add_problem_handlers(app: FastAPI) -> None:
    """Answer every error of the application with Problem Details.

    An invalid parameter gives 422 ``invalid-request``, which names the parameter but not its
    value. Errors of the framework, such as 404 and 405, and unexpected ones (500) have the type
    ``about:blank`` and no detail.
    """
    raise NotImplementedError
