"""POST /embeddings: the response, every error of the contract, limits, start, concurrency, leaks.

Analysis is tested in face-analysis; here a fake embedder stands in for YuNet and SFace, and the
tests check how the service translates requests, results and errors.
"""

import base64
import json
import logging
import os
import re
import sys
import tempfile
import threading
import time
import traceback
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, suppress
from decimal import Decimal
from http import HTTPStatus
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import numpy.typing as npt
import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from biometric_service.app import create_app
from biometric_service.problems import MEDIA_TYPE, TYPE_PREFIX, Problem
from biometric_service.settings import Settings
from face_analysis import models
from face_analysis.embedding import (
    FaceEmbedder,
    FaceEmbedding,
    FaceTooSmallError,
    NoFaceError,
    SeveralFacesError,
)
from face_analysis.images import BgrImage, Template

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def unit_vector(size: int, seed: int) -> Template:
    vector = np.random.default_rng(seed).standard_normal(size).astype(np.float32)
    template: Template = (vector / np.linalg.norm(vector)).astype(np.float32)
    return template


TEMPLATE = unit_vector(128, seed=7)


def noise(height: int = 48, width: int = 64, seed: int = 0) -> BgrImage:
    image: BgrImage = np.random.default_rng(seed).integers(
        0, 256, (height, width, 3), dtype=np.uint8
    )
    return image


def encode(extension: str, image: npt.NDArray[np.integer[Any]]) -> bytes:
    encoded, buffer = cv2.imencode(extension, image)
    assert encoded
    return buffer.tobytes()


PNG = encode(".png", noise())


class FakeEmbedder:
    """Returns ``outcome`` or raises it; records the images and how many calls overlap."""

    def __init__(
        self,
        outcome: FaceEmbedding | Exception | None = None,
        *,
        delay: float = 0.0,
    ) -> None:
        self.outcome = (
            FaceEmbedding(template=TEMPLATE, confidence=0.93) if outcome is None else outcome
        )
        self.delay = delay
        self.images: list[BgrImage] = []
        self.active = 0
        self.peak = 0
        self._guard = threading.Lock()

    def embed(self, image: BgrImage) -> FaceEmbedding:
        with self._guard:
            self.images.append(image)
            self.active += 1
            self.peak = max(self.peak, self.active)
        try:
            time.sleep(self.delay)
            if isinstance(self.outcome, Exception):
                raise self.outcome
            return self.outcome
        finally:
            with self._guard:
                self.active -= 1


class ServerLog:
    """Keeps what uvicorn would log about an exception that leaves the application."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.entries: list[str] = []

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await self.app(scope, receive, send)
        except Exception as error:
            self.entries.append("".join(traceback.format_exception(error)))
            raise


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(model_directory=tmp_path)


@pytest.fixture
def embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture
def client(settings: Settings, embedder: FakeEmbedder) -> Iterator[TestClient]:
    with TestClient(create_app(settings, lambda _: embedder)) as test_client:
        yield test_client


def post(
    client: TestClient,
    content: bytes | Iterator[bytes] = PNG,
    content_type: str | None = "image/png",
    params: dict[str, str] | None = None,
) -> Response:
    headers = {"Content-Type": content_type} if content_type else {}
    return client.post(
        "/embeddings",
        params={"variant": "S"} if params is None else params,
        content=content,
        headers=headers,
    )


def assert_problem(response: Response, status: int, name: str) -> dict[str, Any]:
    """Check Problem Details of the contract; ``name`` is the end of ``type``, or about:blank."""
    assert response.status_code == status, response.text
    assert response.headers["content-type"].split(";")[0].strip() == MEDIA_TYPE
    body: dict[str, Any] = response.json()
    Problem.model_validate(body)
    assert body["status"] == status
    assert body["title"]
    if name == "about:blank":
        assert body["type"] == "about:blank"
        # RFC 9457, section 4.2.1
        assert body["title"] == HTTPStatus(status).phrase
        assert body.get("detail") is None
    else:
        assert body["type"] == TYPE_PREFIX + name
    return body


# The response


def test_image_with_one_face_gives_its_embedding_and_the_models(
    client: TestClient, embedder: FakeEmbedder
) -> None:
    response = post(client)

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].split(";")[0] == "application/json"
    body = response.json()
    assert set(body) == {"embedding", "detection", "recognition"}
    assert len(body["embedding"]) == 128
    np.testing.assert_allclose(body["embedding"], TEMPLATE, rtol=1e-6)
    assert body["detection"] == {
        "confidence": pytest.approx(0.93),
        "model": {"name": models.YUNET.name, "version": models.YUNET.version},
    }
    assert body["recognition"] == {
        "model": {"name": models.SFACE.name, "version": models.SFACE.version}
    }


def test_embedder_gets_the_decoded_image(client: TestClient, embedder: FakeEmbedder) -> None:
    post(client)

    assert len(embedder.images) == 1
    assert embedder.images[0].dtype == np.uint8
    assert np.array_equal(embedder.images[0], noise())


def test_jpeg_is_accepted(client: TestClient, embedder: FakeEmbedder) -> None:
    response = post(client, encode(".jpg", noise(40, 50)), "image/jpeg")

    assert response.status_code == 200, response.text
    assert embedder.images[0].shape == (40, 50, 3)


# Errors of the contract


@pytest.mark.parametrize(
    ("content", "content_type"),
    [
        pytest.param(PNG, "text/plain", id="png-as-text"),
        pytest.param(PNG, "application/octet-stream", id="png-as-octet-stream"),
        pytest.param(PNG, None, id="no-content-type"),
        pytest.param(encode(".bmp", noise()), "image/bmp", id="bmp"),
        pytest.param(b"GIF89a" + bytes(100), "image/gif", id="gif"),
        pytest.param(encode(".bmp", noise()), "image/png", id="bmp-labelled-png"),
        pytest.param(encode(".webp", noise()), "image/jpeg", id="webp-labelled-jpeg"),
        pytest.param(b"GIF89a" + bytes(100), "image/png", id="gif-labelled-png"),
        pytest.param(b"", "image/png", id="empty-body"),
    ],
)
def test_other_than_jpeg_or_png_is_unsupported(
    client: TestClient, embedder: FakeEmbedder, content: bytes, content_type: str | None
) -> None:
    assert_problem(post(client, content, content_type), 415, "unsupported-image")
    assert embedder.images == []


def test_several_images_in_one_request_are_unsupported(
    client: TestClient, embedder: FakeEmbedder
) -> None:
    response = client.post(
        "/embeddings",
        params={"variant": "S"},
        files=[("image", ("a.png", PNG, "image/png")), ("image", ("b.png", PNG, "image/png"))],
    )

    assert_problem(response, 415, "unsupported-image")
    assert embedder.images == []


@pytest.mark.parametrize(
    ("content", "content_type"),
    [
        pytest.param(PNG_SIGNATURE + bytes(range(256)), "image/png", id="png"),
        pytest.param(PNG[: len(PNG) // 2], "image/png", id="truncated-png"),
        pytest.param(b"\xff\xd8\xff\xe0" + bytes(range(256)), "image/jpeg", id="jpeg"),
    ],
)
def test_damaged_image_is_undecodable(
    client: TestClient, embedder: FakeEmbedder, content: bytes, content_type: str
) -> None:
    assert_problem(post(client, content, content_type), 400, "undecodable-image")
    assert embedder.images == []


@pytest.mark.parametrize(
    ("error", "name"),
    [
        (NoFaceError(), "no-face"),
        (SeveralFacesError(), "several-faces"),
        (FaceTooSmallError(), "face-too-small"),
    ],
)
def test_face_errors(settings: Settings, error: Exception, name: str) -> None:
    with TestClient(create_app(settings, lambda _: FakeEmbedder(error))) as client:
        assert_problem(post(client), 422, name)


@pytest.mark.parametrize(
    "params",
    [
        pytest.param({}, id="missing"),
        pytest.param({"variant": "K"}, id="other-variant"),
        pytest.param({"variant": "s"}, id="lower-case"),
        pytest.param({"variant": ""}, id="empty"),
    ],
)
def test_invalid_variant(
    client: TestClient, embedder: FakeEmbedder, params: dict[str, str]
) -> None:
    body = assert_problem(post(client, params=params), 422, "invalid-request")

    assert "variant" in (body.get("detail") or "")
    assert embedder.images == []


def test_invalid_parameter_is_named_but_its_value_is_not_repeated(client: TestClient) -> None:
    value = "QZXJ-value-of-the-request"

    response = post(client, params={"variant": value})

    body = assert_problem(response, 422, "invalid-request")
    assert "variant" in (body.get("detail") or "")
    assert value not in response.text


def test_body_over_the_limit_is_too_large(tmp_path: Path, embedder: FakeEmbedder) -> None:
    settings = Settings(model_directory=tmp_path, max_request_bytes=len(PNG) - 1)
    with TestClient(create_app(settings, lambda _: embedder)) as client:
        assert_problem(post(client), 413, "request-too-large")
    assert embedder.images == []


def test_unexpected_error_hides_its_message(settings: Settings) -> None:
    hidden = "QZXJ-internal-detail"
    app = create_app(settings, lambda _: FakeEmbedder(RuntimeError(hidden)))
    with TestClient(app, raise_server_exceptions=False) as client:
        response = post(client)

    assert_problem(response, 500, "about:blank")
    assert hidden not in response.text


def test_unknown_path_is_problem_details(client: TestClient) -> None:
    assert_problem(client.get("/no-such-endpoint"), 404, "about:blank")


def test_other_method_is_problem_details(client: TestClient) -> None:
    assert_problem(client.get("/embeddings", params={"variant": "S"}), 405, "about:blank")


# Limits


@pytest.mark.parametrize("chunked", [False, True], ids=["content-length", "chunked"])
@pytest.mark.parametrize(
    ("limit", "status"),
    [
        pytest.param(len(PNG) + 1, 200, id="below"),
        pytest.param(len(PNG), 200, id="at"),
        pytest.param(len(PNG) - 1, 413, id="above"),
    ],
)
def test_request_size_limit(
    tmp_path: Path, embedder: FakeEmbedder, chunked: bool, limit: int, status: int
) -> None:
    settings = Settings(model_directory=tmp_path, max_request_bytes=limit)
    middle = len(PNG) // 2
    with TestClient(create_app(settings, lambda _: embedder)) as client:
        content: bytes | Iterator[bytes] = iter([PNG[:middle], PNG[middle:]]) if chunked else PNG
        request = client.build_request(
            "POST",
            "/embeddings",
            params={"variant": "S"},
            content=content,
            headers={"Content-Type": "image/png"},
        )
        assert ("content-length" in request.headers) is not chunked
        response = client.send(request)

    if status == 200:
        assert response.status_code == 200, response.text
        assert len(embedder.images) == 1
    else:
        assert_problem(response, 413, "request-too-large")
        assert embedder.images == []


def test_body_is_not_read_far_beyond_the_limit(tmp_path: Path, embedder: FakeEmbedder) -> None:
    chunk_size, chunks, limit = 64 * 1024, 64, 256 * 1024
    settings = Settings(model_directory=tmp_path, max_request_bytes=limit)
    app = create_app(settings, lambda _: embedder)
    read = 0
    sent: list[Message] = []

    async def receive() -> Message:
        nonlocal read
        if read == chunks:
            return {"type": "http.disconnect"}
        read += 1
        body = PNG_SIGNATURE + bytes(chunk_size - 8) if read == 1 else bytes(chunk_size)
        return {"type": "http.request", "body": body, "more_body": read < chunks}

    async def send(message: Message) -> None:
        sent.append(message)

    with TestClient(app) as client:
        scope: Scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": "/embeddings",
            "raw_path": b"/embeddings",
            "root_path": "",
            "query_string": b"variant=S",
            "headers": [
                (b"host", b"testserver"),
                (b"content-type", b"image/png"),
                (b"transfer-encoding", b"chunked"),
            ],
            "client": ("testclient", 50000),
            "server": ("testserver", 80),
            "state": client.app_state.copy(),
        }
        assert client.portal is not None
        client.portal.call(app, scope, receive, send)

    assert sent[0]["type"] == "http.response.start"
    assert sent[0]["status"] == 413
    # Reading stops once the body is over the limit, not after the whole body
    assert read <= limit // chunk_size + 2
    assert embedder.images == []


@pytest.mark.parametrize(
    ("height", "width", "status"),
    [
        (63, 10, 200),
        (64, 10, 200),
        (10, 64, 200),
        (65, 10, 422),
        (10, 65, 422),
    ],
)
@pytest.mark.parametrize(
    ("extension", "content_type"), [(".png", "image/png"), (".jpg", "image/jpeg")]
)
def test_image_side_limit(
    tmp_path: Path,
    embedder: FakeEmbedder,
    height: int,
    width: int,
    status: int,
    extension: str,
    content_type: str,
) -> None:
    settings = Settings(model_directory=tmp_path, max_image_side=64)
    with TestClient(create_app(settings, lambda _: embedder)) as client:
        response = post(client, encode(extension, noise(height, width)), content_type)

    if status == 200:
        assert response.status_code == 200, response.text
    else:
        assert_problem(response, 422, "image-dimensions")
        assert embedder.images == []


def test_default_limits_accept_a_full_hd_image(client: TestClient) -> None:
    response = post(client, encode(".jpg", np.full((1080, 1920, 3), 128, np.uint8)), "image/jpeg")

    assert response.status_code == 200, response.text


# Start


def test_app_can_be_built_without_settings_or_weights(monkeypatch: pytest.MonkeyPatch) -> None:
    # The contract is rendered this way, without starting the service
    monkeypatch.delenv("BIOMETRIC_MODEL_DIRECTORY", raising=False)

    create_app()


def test_service_does_not_start_without_the_model_directory_setting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("BIOMETRIC_MODEL_DIRECTORY", raising=False)

    with pytest.raises(ValueError), TestClient(create_app()):  # noqa: PT011
        pass


def test_service_does_not_start_without_the_weights(tmp_path: Path) -> None:
    with (
        pytest.raises(models.ModelError, match="not found"),
        TestClient(create_app(Settings(model_directory=tmp_path))),
    ):
        pass


def test_service_does_not_start_when_a_checksum_differs(tmp_path: Path) -> None:
    for model in models.DOWNLOADED:
        (tmp_path / model.filename).write_bytes(b"not the expected weights")

    with (
        pytest.raises(models.ModelError, match="checksum mismatch"),
        TestClient(create_app(Settings(model_directory=tmp_path))),
    ):
        pass


def test_service_reads_its_settings_from_the_environment_at_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    loaded: list[tuple[Path, float, float]] = []
    embedder = FakeEmbedder()

    def load(
        cls: type[FaceEmbedder],
        model_directory: Path,
        *,
        min_face_size: float,
        background_ratio: float,
    ) -> FakeEmbedder:
        loaded.append((model_directory, min_face_size, background_ratio))
        return embedder

    monkeypatch.setattr(FaceEmbedder, "load", classmethod(load))
    monkeypatch.setenv("BIOMETRIC_MODEL_DIRECTORY", str(tmp_path))
    monkeypatch.setenv("BIOMETRIC_MIN_FACE_SIZE", "42")
    monkeypatch.setenv("BIOMETRIC_BACKGROUND_FACE_RATIO", "0.3")
    monkeypatch.setenv("BIOMETRIC_MAX_IMAGE_SIDE", "64")
    monkeypatch.setenv("BIOMETRIC_MAX_REQUEST_BYTES", str(len(PNG)))
    monkeypatch.setenv("BIOMETRIC_MODEL_POOL_SIZE", "3")

    app = create_app()
    assert loaded == [], "the models are loaded at start, not when the app is built"
    with TestClient(app) as client:
        assert loaded == [(tmp_path, 42, 0.3)] * 3
        assert post(client).status_code == 200
        assert_problem(post(client, encode(".png", noise(65, 10))), 422, "image-dimensions")
        assert_problem(post(client, PNG + b"\0"), 413, "request-too-large")

    assert len(embedder.images) == 1


# Concurrency


def test_concurrent_requests_never_overlap_in_the_embedder(tmp_path: Path) -> None:
    # Room and time for all requests; test_overload.py tests the limits
    settings = Settings(model_directory=tmp_path, max_waiting_requests=8, max_model_wait_seconds=60)
    embedders: list[FakeEmbedder] = []

    def load(_: Settings) -> FakeEmbedder:
        embedders.append(FakeEmbedder(delay=0.05))
        return embedders[-1]

    with (
        TestClient(create_app(settings, load)) as client,
        ThreadPoolExecutor(8) as pool,
    ):
        responses = list(pool.map(lambda _: post(client), range(8)))

    assert [response.status_code for response in responses] == [200] * 8
    assert sum(len(embedder.images) for embedder in embedders) == 8
    assert max(embedder.peak for embedder in embedders) == 1


def test_service_keeps_working_after_an_unexpected_error(settings: Settings) -> None:
    embedder = FakeEmbedder(RuntimeError("unexpected"))
    with TestClient(
        create_app(settings, lambda _: embedder), raise_server_exceptions=False
    ) as client:
        assert_problem(post(client), 500, "about:blank")
        embedder.outcome = FaceEmbedding(template=TEMPLATE, confidence=0.93)
        # That no model is lost, also after many errors, is tested in test_overload.py
        assert post(client).status_code == 200


# Nothing is written to disk


class WriteAudit:
    """Records the files that Python code opens for writing while ``active``.

    An audit hook cannot be removed, so there is one for the whole module. Files written by native
    code, such as ``cv2.imwrite``, are not seen.
    """

    def __init__(self) -> None:
        self.active = False
        self.paths: list[str] = []
        sys.addaudithook(self._hook)

    def _hook(self, event: str, arguments: tuple[Any, ...]) -> None:
        if self.active and event == "open":
            path, _, flags = arguments
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT):
                self.paths.append(str(path))

    @contextmanager
    def record(self) -> Iterator[list[str]]:
        self.paths = []
        self.active = True
        try:
            yield self.paths
        finally:
            self.active = False


@pytest.fixture(scope="module")
def write_audit() -> WriteAudit:
    return WriteAudit()


def test_write_audit_sees_written_and_temporary_files(
    write_audit: WriteAudit, tmp_path: Path
) -> None:
    with write_audit.record() as written:
        (tmp_path / "file").write_bytes(b"1")
        with tempfile.TemporaryFile() as file:
            file.write(b"1")

    assert len(written) >= 2


@pytest.mark.parametrize("outcome", [None, NoFaceError(), RuntimeError("unexpected")])
def test_request_writes_nothing_to_disk(
    settings: Settings, write_audit: WriteAudit, outcome: Exception | None
) -> None:
    # Over 1 MiB, the size from which Starlette moves uploaded files to disk
    content = encode(".png", noise(700, 700))
    assert len(content) > 1024 * 1024
    embedder = FakeEmbedder(outcome)
    app = create_app(settings, lambda _: embedder)
    with (
        TestClient(app, raise_server_exceptions=False) as client,
        write_audit.record() as written,
    ):
        post(client, content)

    assert len(embedder.images) == 1
    assert written == []


# No image bytes and no embedding values in logs or error bodies


# A multiple of 3, so that base64 of the whole body contains the base64 of every piece. Any part of
# 2 * 24 - 1 = 47 bytes or more contains a whole piece, wherever the part starts.
PIECE = 24

NUMBER = re.compile(r"(\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
SIGNIFICANT_DIGITS = 6


def needles(body: bytes) -> list[str]:
    """Ways in which a piece of the body could show up in text."""
    found = []
    for start in range(0, len(body) - PIECE + 1, PIECE):
        piece = body[start : start + PIECE]
        # Byte by byte, because the repr of the piece may choose other quotes than that of the whole
        written = "".join(repr(bytes([byte]))[2:-1] for byte in piece)
        found += [
            written,
            written.replace("'", "\\'"),
            piece.hex(),
            piece.hex(" "),
            base64.b64encode(piece).decode(),
            piece.decode("latin-1"),
        ]
    return found


def shown_values(text: str, template: Template) -> list[str]:
    """The numbers in the text that are a value of the embedding, compared as numbers."""
    values = np.abs(template[template != 0].astype(np.float64))
    # Rounding moves a value by at most half a unit of its last significant digit; a little more is
    # allowed for the error of floating-point numbers
    tolerance = 0.501 * 10.0 ** (np.floor(np.log10(values)) - SIGNIFICANT_DIGITS + 1)
    found = []
    for match in NUMBER.finditer(text):
        digits = match[1].replace(".", "").lstrip("0")
        if len(digits) < SIGNIFICANT_DIGITS:
            continue
        if (np.abs(values - float(match[0])) <= tolerance).any():
            found.append(match[0])
    return found


def leaks(text: str, body: bytes, template: Template) -> list[str]:
    """What ``text`` shows of the image ``body`` or of the values of ``template``; empty if nothing.

    Finds every contiguous part of ``body`` of at least 72 bytes, wherever it starts, written as
    the ``repr`` of bytes, hex with or without spaces, or latin-1. Whether the ``repr`` escapes a
    quote depends on the other bytes in it; both ways are found. Base64 is found for the whole
    body and for a part that starts at a multiple of 3. A shorter part may be missed.

    Finds every number in ``text`` that is a value of ``template`` rounded to 6 or more significant
    digits, in plain or in scientific notation; so also the ``str``, ``repr`` and JSON of the
    vector. Zeros before the first other digit are not significant. The sign is ignored. A number
    written with fewer significant digits is never found, so a duration in a log is not a leak.

    An empty ``body`` or ``template`` is never found.
    """
    return [needle for needle in needles(body) if needle in text] + shown_values(text, template)


def answer_text(response: Response) -> str:
    """The body of the answer to search for leaks: as sent, and every string in its JSON decoded.

    As sent means ``response.text`` and also the bytes of the body read as latin-1, because the
    text has replacement characters in place of bytes that are not valid in its encoding.

    JSON doubles the backslashes of a ``repr``, so ``leaks`` misses it in the body as sent. Strings
    are taken from any depth, names of members too, and are kept apart from each other. If the body
    is not JSON, only the body as sent, in both readings.
    """
    found = [response.text, response.content.decode("latin-1")]

    def collect(value: object) -> None:
        if isinstance(value, str):
            found.append(value)
        elif isinstance(value, dict):
            for name, member in value.items():
                collect(name)
                collect(member)
        elif isinstance(value, list):
            for item in value:
                collect(item)

    with suppress(ValueError):
        collect(response.json())
    return "\n".join(found)


@pytest.mark.parametrize(
    "shown",
    [
        lambda body, template: repr(body),
        lambda body, template: body.hex(),
        lambda body, template: base64.b64encode(body).decode(),
        lambda body, template: body.decode("latin-1"),
        lambda body, template: str(template),
        lambda body, template: repr(template),
        lambda body, template: str(template.tolist()),
        lambda body, template: json.dumps(template.tolist()),
        lambda body, template: repr(template[-3:].tolist()),
        lambda body, template: repr(body[:200]),
        lambda body, template: repr(body[-200:]),
        lambda body, template: answer_text(Response(500, json={"detail": repr(body)})),
        lambda body, template: answer_text(Response(500, json={"detail": repr(body[:200])})),
        lambda body, template: answer_text(Response(500, json={"detail": repr(body[-200:])})),
    ],
)
def test_leak_check_finds_bytes_and_values(shown: Callable[[bytes, Template], str]) -> None:
    template = unit_vector(127, seed=3)

    assert leaks(shown(PNG, template), PNG, template)
    assert leaks("POST /embeddings?variant=S 422 no-face 0.012 s", PNG, template) == []


def random_bytes(size: int, seed: int) -> bytes:
    return np.random.default_rng(seed).integers(0, 256, size, dtype=np.uint8).tobytes()


def quoted_text(single_every: int | None, double_at: slice | None) -> bytes:
    """300 random letters with unprintable bytes and single or double quotes among them."""
    letters = np.random.default_rng(11).integers(ord("a"), ord("z") + 1, 300, dtype=np.uint8)
    letters[::5] = 0x89  # or the latin-1 form would be the same as the repr
    if single_every is not None:
        letters[::single_every] = ord("'")
    if double_at is not None:
        letters[double_at] = ord('"')
    return letters.tobytes()


NO_TEMPLATE: Template = np.zeros(0, dtype=np.float32)
RANDOM_BODY = random_bytes(300, seed=1)

# The forms of writing that are found wherever the part starts
ANY_START_FORMS: list[Any] = [
    pytest.param(repr, id="repr"),
    pytest.param(lambda part: part.hex(), id="hex"),
    pytest.param(lambda part: part.hex(" "), id="hex-with-spaces"),
    pytest.param(lambda part: part.decode("latin-1"), id="latin-1"),
]


def missed_starts(
    write: Callable[[bytes], str], body: bytes, size: int, starts: range | list[int]
) -> list[int]:
    """The starts of the parts of ``size`` bytes that ``leaks`` does not find inside a message."""
    assert all(0 <= start <= len(body) - size for start in starts)
    return [
        start
        for start in starts
        if not leaks(f"failed on {write(body[start : start + size])} (0.012 s)", body, NO_TEMPLATE)
    ]


@pytest.mark.parametrize("size", [72, 73, 200])
@pytest.mark.parametrize("write", ANY_START_FORMS)
def test_leak_check_finds_a_part_from_any_start(write: Callable[[bytes], str], size: int) -> None:
    starts = range(len(RANDOM_BODY) - size + 1)

    assert missed_starts(write, RANDOM_BODY, size, starts) == []


@pytest.mark.parametrize("write", ANY_START_FORMS)
def test_leak_check_finds_a_part_from_anywhere_in_a_whole_image(
    write: Callable[[bytes], str],
) -> None:
    last = len(PNG) - 72
    # 97 is prime, so the starts fall differently on any grid of pieces
    starts = [*range(0, last, 97), last - 1, last]

    assert missed_starts(write, PNG, 72, starts) == []


@pytest.mark.parametrize("length", [72, 73, 95, 96, 97])
@pytest.mark.parametrize("write", ANY_START_FORMS)
def test_leak_check_finds_every_part_of_a_short_body(
    write: Callable[[bytes], str], length: int
) -> None:
    assert missed_starts(write, RANDOM_BODY[:length], 72, range(length - 72 + 1)) == []


@pytest.mark.parametrize(
    ("body", "escaped"),
    [
        pytest.param(quoted_text(7, None), {False}, id="only-single"),
        pytest.param(quoted_text(None, slice(None, None, 7)), {False}, id="only-double"),
        pytest.param(quoted_text(7, slice(3, None, 11)), {True}, id="both-everywhere"),
        # Parts with the one double quote escape every single quote, also those far from it
        pytest.param(quoted_text(7, slice(150, 151)), {False, True}, id="one-double"),
    ],
)
def test_leak_check_finds_a_repr_with_and_without_escaped_quotes(
    body: bytes, escaped: set[bool]
) -> None:
    starts = range(len(body) - 72 + 1)
    assert {"\\'" in repr(body[start : start + 72]) for start in starts} == escaped

    assert missed_starts(repr, body, 72, starts) == []


@pytest.mark.parametrize("size", [72, 73, 74, 200])
def test_leak_check_finds_base64_of_a_part_that_starts_at_a_multiple_of_3(size: int) -> None:
    starts = range(0, len(RANDOM_BODY) - size + 1, 3)

    assert (
        missed_starts(lambda part: base64.b64encode(part).decode(), RANDOM_BODY, size, starts) == []
    )


@pytest.mark.parametrize("length", [72, 73, 74, 299, 300])
def test_leak_check_finds_base64_of_the_whole_body(length: int) -> None:
    body = RANDOM_BODY[:length]

    assert leaks(base64.b64encode(body).decode(), body, NO_TEMPLATE)


@pytest.mark.parametrize(
    "write",
    [*ANY_START_FORMS, pytest.param(lambda part: base64.b64encode(part).decode(), id="base64")],
)
def test_leak_check_does_not_find_other_bytes(write: Callable[[bytes], str]) -> None:
    assert leaks(write(random_bytes(300, seed=2)), RANDOM_BODY, NO_TEMPLATE) == []


@pytest.mark.parametrize(
    "text", ["", "b''", "POST /embeddings 422 0.012 s", repr(PNG), PNG.hex(), str(TEMPLATE)]
)
def test_leak_check_never_finds_an_empty_body_or_template(text: str) -> None:
    assert leaks(text, b"", NO_TEMPLATE) == []


def test_leak_check_with_an_empty_body_still_finds_the_values_and_the_reverse() -> None:
    assert leaks(str(TEMPLATE.tolist()), b"", TEMPLATE)
    assert leaks(repr(PNG), b"", TEMPLATE) == []
    assert leaks(repr(PNG), PNG, NO_TEMPLATE)
    assert leaks(str(TEMPLATE.tolist()), PNG, NO_TEMPLATE) == []


def json_answer(value: object, *, ensure_ascii: bool = False) -> Response:
    content = json.dumps(value, ensure_ascii=ensure_ascii).encode()
    return Response(500, headers={"Content-Type": MEDIA_TYPE}, content=content)


# JSON changes its backslashes, its quotes and its control character
ESCAPED_IN_JSON = "QZXJ \\x89 \\\\ \" ' \n end"


@pytest.mark.parametrize("ensure_ascii", [False, True])
@pytest.mark.parametrize(
    "value",
    [
        pytest.param(ESCAPED_IN_JSON, id="top-level"),
        pytest.param({"title": "Error", "detail": ESCAPED_IN_JSON}, id="value"),
        pytest.param({ESCAPED_IN_JSON: None}, id="name"),
        pytest.param([1, "first", ESCAPED_IN_JSON], id="item"),
        pytest.param({"errors": [{"loc": ["body", {"input": ESCAPED_IN_JSON}]}]}, id="deep-value"),
        pytest.param([[{"errors": {ESCAPED_IN_JSON: {"a": 1}}}]], id="deep-name"),
    ],
)
def test_answer_text_has_the_body_as_sent_and_its_strings_decoded(
    value: object, ensure_ascii: bool
) -> None:
    response = json_answer(value, ensure_ascii=ensure_ascii)
    assert ESCAPED_IN_JSON not in response.text

    text = answer_text(response)

    assert response.text in text
    assert ESCAPED_IN_JSON in text


def test_answer_text_has_every_string() -> None:
    strings = [f"\\{number}\\" for number in range(8)]
    a, b, c, d, e, f, g, h = strings

    text = answer_text(json_answer({a: b, c: [d, {e: f}, [g]], h: 1}))

    assert [string for string in strings if string not in text] == []


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(["\\one", "\\two"], id="items"),
        pytest.param({"\\one": "\\two"}, id="name-and-value"),
        pytest.param({"a": "\\one", "\\two": 1}, id="value-and-next-name"),
        pytest.param([["\\one"], ["\\two"]], id="lists"),
    ],
)
def test_answer_text_keeps_strings_apart(value: object) -> None:
    text = answer_text(json_answer(value))

    assert "\\one\\two" not in text
    assert "\\two\\one" not in text


@pytest.mark.parametrize("content", [b"null", b"true", b"12.5", b"[]", b"{}", b'{"status": 500}'])
def test_answer_text_accepts_json_with_nothing_to_decode(content: bytes) -> None:
    assert content.decode() in answer_text(Response(500, content=content))


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(b"", id="empty"),
        pytest.param(b"Internal Server Error", id="text"),
        pytest.param(b'{"detail": "b\'\\\\x89', id="truncated-json"),
        pytest.param(b'{"detail": "x"} {"detail": "y"}', id="two-documents"),
        pytest.param(PNG, id="not-utf-8"),
    ],
)
@pytest.mark.parametrize("content_type", ["text/plain", MEDIA_TYPE])
def test_answer_text_of_other_than_json_is_only_the_body_as_sent(
    content: bytes, content_type: str
) -> None:
    response = Response(500, headers={"Content-Type": content_type}, content=content)

    text = answer_text(response)

    as_latin_1 = content.decode("latin-1")
    assert response.text in text
    assert as_latin_1 in text
    # At most separators are left without the two readings
    rest = text.replace(as_latin_1, "").replace(response.text, "")
    assert [character for character in rest if character.isalnum()] == []


@pytest.mark.parametrize("content_type", ["text/plain", "text/plain; charset=ascii", MEDIA_TYPE])
@pytest.mark.parametrize(
    "content",
    [
        pytest.param("za\u017c\u00f3\u0142\u0107".encode(), id="text"),
        pytest.param('{"detail": "za\u017c\u00f3\u0142\u0107"}'.encode(), id="json"),
        pytest.param(b"\xff\x00\xfe\x89", id="not-utf-8"),
    ],
)
def test_answer_text_has_both_readings_of_the_body(content: bytes, content_type: str) -> None:
    response = Response(500, headers={"Content-Type": content_type}, content=content)

    text = answer_text(response)

    assert response.text in text
    assert content.decode("latin-1") in text


@pytest.mark.parametrize("content_type", ["image/png", "text/plain", MEDIA_TYPE])
@pytest.mark.parametrize(
    ("before", "after"),
    [
        pytest.param(b"", b"", id="alone"),
        pytest.param(b"cannot decode ", b" (0.012 s)", id="in-text"),
        pytest.param(b'{"detail": "', b'"}', id="in-json"),
    ],
)
def test_leak_check_finds_raw_bytes_of_the_image_in_an_answer(
    before: bytes, after: bytes, content_type: str
) -> None:
    last = len(PNG) - 72

    for start in (*range(0, last, 97), last):
        content = before + PNG[start : start + 72] + after
        response = Response(500, headers={"Content-Type": content_type}, content=content)
        assert leaks(answer_text(response), PNG, NO_TEMPLATE), start


@pytest.mark.parametrize("ensure_ascii", [False, True])
@pytest.mark.parametrize("write", ANY_START_FORMS)
def test_leak_check_finds_a_part_of_the_image_inside_json(
    write: Callable[[bytes], str], ensure_ascii: bool
) -> None:
    last = len(PNG) - 72

    for start in (0, 1, last // 2, last - 1, last):
        shown = write(PNG[start : start + 72])
        for value in ({"detail": shown}, {"errors": [{shown: 1}]}):
            text = answer_text(json_answer(value, ensure_ascii=ensure_ascii))
            assert leaks(text, PNG, NO_TEMPLATE), start


def test_leak_check_of_an_answer_finds_values_and_nothing_in_a_harmless_one() -> None:
    problem = {"type": "about:blank", "title": "Internal Server Error", "status": 500}

    assert leaks(answer_text(json_answer({"embedding": TEMPLATE.tolist()})), PNG, TEMPLATE)
    assert leaks(answer_text(json_answer({"detail": str(TEMPLATE)})), PNG, TEMPLATE)
    assert leaks(answer_text(json_answer(problem)), PNG, TEMPLATE) == []


# Values that are short, that carry when rounded, or that are very small
EDGE_VALUES: Template = np.array([0.5, 0.1, 1.0, 0.03, 1.2345678e-7, -0.0625], dtype=np.float32)


def scientific(value: float, digits: int) -> str:
    """``value`` rounded to ``digits`` significant digits, such as 2.94693e-02."""
    return f"{value:.{digits - 1}e}"


def plain(value: float, digits: int) -> str:
    """``value`` rounded to ``digits`` significant digits, such as 0.0294693."""
    return format(Decimal(scientific(value, digits)), "f")


def short_exponent(value: float, digits: int) -> str:
    """As JavaScript writes it, such as 2.94693e-2."""
    mantissa, exponent = scientific(value, digits).split("e")
    return f"{mantissa}e{int(exponent)}"


NOTATIONS: list[Any] = [
    pytest.param(plain, id="plain"),
    pytest.param(scientific, id="scientific"),
    pytest.param(lambda value, digits: scientific(value, digits).upper(), id="upper-case"),
    pytest.param(short_exponent, id="short-exponent"),
]


@pytest.mark.parametrize("digits", [6, 7, 8, 9, 12, 17])
@pytest.mark.parametrize("write", NOTATIONS)
@pytest.mark.parametrize("template", [TEMPLATE, EDGE_VALUES], ids=["vector", "edge-values"])
def test_leak_check_finds_every_value_with_6_or_more_digits(
    template: Template, write: Callable[[float, int], str], digits: int
) -> None:
    missed = [
        index
        for index, value in enumerate(template.tolist())
        if not leaks(f"failed on {write(value, digits)} s", b"", template[index : index + 1])
    ]

    assert missed == []


@pytest.mark.parametrize("digits", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("write", NOTATIONS)
@pytest.mark.parametrize("template", [TEMPLATE, EDGE_VALUES], ids=["vector", "edge-values"])
def test_leak_check_never_finds_a_value_with_fewer_than_6_digits(
    template: Template, write: Callable[[float, int], str], digits: int
) -> None:
    text = " ".join(f"{write(value, digits)} s" for value in template.tolist())

    assert leaks(text, b"", template) == []


def test_leak_check_never_finds_a_zero() -> None:
    template: Template = np.zeros(3, dtype=np.float32)

    assert leaks("0 0.0 0.012 s 0.000000 0.00000000 0.000000e+00", b"", template) == []


@pytest.mark.parametrize(
    "message",
    ["{}", "[{}]", "[0.5,{},0.5]", "value={}", "float32({})", "it was {}.", '"{}"', "{}s"],
)
@pytest.mark.parametrize("write", NOTATIONS)
def test_leak_check_finds_a_value_next_to_other_characters(
    write: Callable[[float, int], str], message: str
) -> None:
    value = float(TEMPLATE[1])

    assert leaks(message.format(write(value, 6)), b"", TEMPLATE)


@pytest.mark.parametrize("write", NOTATIONS)
def test_leak_check_ignores_the_sign_of_a_value(write: Callable[[float, int], str]) -> None:
    for value in (float(TEMPLATE.max()), float(TEMPLATE.min())):
        number = write(abs(value), 6)
        for sign in ("", "-", "+"):
            assert leaks(f"{sign}{number}", b"", TEMPLATE), (value > 0, sign)


@pytest.mark.parametrize(
    "write",
    [
        pytest.param(str, id="str"),
        pytest.param(repr, id="repr"),
        pytest.param(lambda template: str(template.tolist()), id="list"),
        pytest.param(lambda template: json.dumps(template.tolist()), id="json"),
        pytest.param(lambda template: " ".join(map(str, template)), id="str-of-values"),
        pytest.param(lambda template: repr(list(template)), id="repr-of-values"),
    ],
)
def test_leak_check_finds_a_vector_in_either_notation(write: Callable[[Template], str]) -> None:
    # numpy writes the first in scientific and the second in plain notation
    assert "e-" in str(TEMPLATE)
    assert "e-" not in str(BAD_TEMPLATE)

    for template in (TEMPLATE, BAD_TEMPLATE):
        assert leaks(write(template), b"", template)
        assert leaks(write(template[-3:]), b"", template)


def test_leak_check_does_not_find_other_numbers() -> None:
    others = unit_vector(128, seed=8).tolist()
    for value in TEMPLATE.tolist():
        rounded = Decimal(scientific(value, 6))
        last_digit = Decimal((0, (1,), int(rounded.as_tuple().exponent)))
        # The same first 5 digits, or the same digits at another place
        others += [rounded + 2 * last_digit, rounded.scaleb(-3), rounded.scaleb(3)]
        others += [f"9{abs(rounded):f}", f"9{scientific(abs(value), 6)}"]
    text = " ".join(str(other) for other in others)

    assert leaks(text, b"", TEMPLATE) == []


BAD_TEMPLATE = unit_vector(127, seed=3)


@pytest.mark.parametrize(
    ("content", "content_type", "outcome", "limits"),
    [
        pytest.param(PNG, "image/png", None, {}, id="success"),
        pytest.param(PNG, "image/png", NoFaceError(), {}, id="no-face"),
        pytest.param(PNG, "image/png", SeveralFacesError(), {}, id="several-faces"),
        pytest.param(PNG, "image/png", FaceTooSmallError(), {}, id="face-too-small"),
        pytest.param(PNG, "image/png", None, {"max_image_side": 32}, id="image-dimensions"),
        pytest.param(PNG, "image/png", None, {"max_request_bytes": 100}, id="request-too-large"),
        pytest.param(PNG, "text/plain", None, {}, id="unsupported-type"),
        pytest.param(encode(".bmp", noise()), "image/png", None, {}, id="unsupported-content"),
        pytest.param(PNG_SIGNATURE + PNG[100:], "image/png", None, {}, id="undecodable"),
        pytest.param(PNG, "image/png", RuntimeError("unexpected"), {}, id="unexpected-exception"),
        pytest.param(
            PNG,
            "image/png",
            FaceEmbedding(template=BAD_TEMPLATE, confidence=0.9),
            {},
            id="unexpected-exception-with-the-values-in-its-message",
        ),
    ],
)
def test_neither_logs_nor_errors_contain_the_image_or_the_embedding(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
    content: bytes,
    content_type: str,
    outcome: FaceEmbedding | Exception | None,
    limits: dict[str, int],
) -> None:
    caplog.set_level(logging.DEBUG)
    embedder = FakeEmbedder(outcome)
    template = (
        embedder.outcome.template if isinstance(embedder.outcome, FaceEmbedding) else TEMPLATE
    )
    server = ServerLog(create_app(Settings(model_directory=tmp_path, **limits), lambda _: embedder))

    with TestClient(server, raise_server_exceptions=False) as client:
        response = post(client, content, content_type)

    captured = capfd.readouterr()
    logs = caplog.text + captured.out + captured.err + "".join(server.entries)
    assert leaks(logs, content, template) == []
    if response.status_code == 200:
        assert leaks(answer_text(response), content, np.zeros(0, dtype=np.float32)) == []
    else:
        assert response.headers["content-type"].split(";")[0] == MEDIA_TYPE
        assert leaks(answer_text(response), content, template) == []


class HeldEmbedder(FakeEmbedder):
    """Works on its image until ``release``."""

    def __init__(self) -> None:
        super().__init__()
        self.started = threading.Event()
        self.release = threading.Event()

    def embed(self, image: BgrImage) -> FaceEmbedding:
        self.started.set()
        assert self.release.wait(5), "the test did not release the embedder"
        return super().embed(image)


@pytest.mark.parametrize("waiting", [0, 1], ids=["no-place-is-left", "no-embedder-in-time"])
def test_neither_logs_nor_the_error_of_an_overloaded_service_contain_the_image(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capfd: pytest.CaptureFixture[str],
    waiting: int,
) -> None:
    caplog.set_level(logging.DEBUG)
    embedder = HeldEmbedder()
    settings = Settings(
        model_directory=tmp_path,
        model_pool_size=1,
        max_waiting_requests=waiting,
        max_model_wait_seconds=0.1,
    )
    server = ServerLog(create_app(settings, lambda _: embedder))

    with (
        TestClient(server, raise_server_exceptions=False) as client,
        ThreadPoolExecutor(1) as pool,
    ):
        working = pool.submit(post, client)
        try:
            assert embedder.started.wait(5)
            response = post(client)
        finally:
            embedder.release.set()
        assert working.result().status_code == 200

    assert_problem(response, 503, "overloaded")
    captured = capfd.readouterr()
    logs = caplog.text + captured.out + captured.err + "".join(server.entries)
    assert leaks(logs, PNG, TEMPLATE) == []
    assert leaks(answer_text(response), PNG, TEMPLATE) == []
