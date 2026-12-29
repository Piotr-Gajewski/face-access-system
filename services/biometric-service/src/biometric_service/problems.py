"""Errors as Problem Details (RFC 9457).

No error repeats anything from the request, because the request holds a face.
"""

from collections.abc import Mapping
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException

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
        self,
        status: HTTPStatus,
        name: str,
        title: str,
        detail: str | None = None,
        *,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(title)
        self.headers = headers
        self.problem = Problem(
            type=TYPE_PREFIX + name, title=title, status=int(status), detail=detail
        )


def add_problem_handlers(app: FastAPI) -> None:
    """Answer every error of the application with Problem Details.

    An invalid parameter gives 422 ``invalid-request``, which names the parameter but not its
    value. Errors of the framework, such as 404 and 405, and unexpected ones (500) have the type
    ``about:blank`` and no detail.
    """
    app.add_exception_handler(ProblemError, _problem_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(Exception, _unexpected_error)


def _respond(problem: Problem, headers: Mapping[str, str] | None = None) -> JSONResponse:
    return JSONResponse(
        problem.model_dump(exclude_none=True),
        status_code=problem.status,
        headers=headers,
        media_type=MEDIA_TYPE,
    )


def _blank(status: int) -> Problem:
    return Problem(type="about:blank", title=HTTPStatus(status).phrase, status=status)


# Starlette types handlers with Exception, so each one checks for the class it is registered for


def _problem_error(request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, ProblemError)  # noqa: S101
    return _respond(error.problem, error.headers)


def _validation_error(request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)  # noqa: S101
    # Only the place and the message: "input" of each error repeats the value
    detail = "; ".join(
        f"{' '.join(str(part) for part in item['loc'])}: {item['msg']}" for item in error.errors()
    )
    invalid = ProblemError(
        HTTPStatus.UNPROCESSABLE_ENTITY, "invalid-request", "Invalid request", detail
    )
    return _respond(invalid.problem)


def _http_error(request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, HTTPException)  # noqa: S101
    return _respond(_blank(error.status_code), error.headers)


def _unexpected_error(request: Request, error: Exception) -> JSONResponse:
    return _respond(_blank(HTTPStatus.INTERNAL_SERVER_ERROR))
