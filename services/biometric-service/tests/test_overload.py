"""POST /embeddings under load: the pool, both limits, the order of errors, what returns when.

The requests are ASGI calls on one event loop, because a test client cannot show whether the
service asked for the body, nor hold a body back or disconnect.
"""

import asyncio
import json
import threading
import time
from collections.abc import AsyncIterator, Callable, Coroutine, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.types import Message, Scope

from biometric_service.app import create_app
from biometric_service.problems import MEDIA_TYPE, TYPE_PREFIX, Problem
from biometric_service.settings import Settings
from face_analysis.embedding import FaceEmbedder, FaceEmbedding, NoFaceError
from face_analysis.images import BgrImage

# Limits of a test that hangs. No passing test comes near them.
TEST_SECONDS = 30
STUCK_SECONDS = 5


def png() -> bytes:
    noise = np.random.default_rng(0).integers(0, 256, (48, 64, 3), dtype=np.uint8)
    encoded, buffer = cv2.imencode(".png", noise)
    assert encoded
    return buffer.tobytes()


PNG = png()
DAMAGED_PNG = PNG[: len(PNG) // 2]
RESULT = FaceEmbedding(template=np.full(128, 128**-0.5, dtype=np.float32), confidence=0.9)
INVALID_RESULT = FaceEmbedding(template=np.ones(127, dtype=np.float32), confidence=0.9)


class Models:
    """Makes the embedders of one service and holds their calls while the gate is closed."""

    def __init__(self) -> None:
        self.embedders: list[HeldEmbedder] = []
        self.loaded_with: list[Settings] = []
        self.outcome: FaceEmbedding | Exception = RESULT
        self.gate = threading.Event()
        self.gate.set()

    def load(self, settings: Settings) -> "HeldEmbedder":
        self.loaded_with.append(settings)
        self.embedders.append(HeldEmbedder(self))
        return self.embedders[-1]

    def close(self) -> None:
        self.gate = threading.Event()

    def open(self) -> None:
        self.gate.set()

    def let_current_finish(self) -> None:
        """Calls that are held now go on; later ones are held."""
        current, self.gate = self.gate, threading.Event()
        current.set()

    @property
    def active(self) -> int:
        return sum(embedder.active for embedder in self.embedders)

    @property
    def calls(self) -> int:
        return sum(embedder.calls for embedder in self.embedders)

    @property
    def peak_of_one(self) -> int:
        return max(embedder.peak for embedder in self.embedders)


class HeldEmbedder:
    def __init__(self, models: Models) -> None:
        self.models = models
        self.active = 0
        self.peak = 0
        self.calls = 0
        self._guard = threading.Lock()

    def embed(self, image: BgrImage) -> FaceEmbedding:
        gate = self.models.gate
        with self._guard:
            self.calls += 1
            self.active += 1
            self.peak = max(self.peak, self.active)
        try:
            if not gate.wait(STUCK_SECONDS):
                raise AssertionError("the test did not open the gate")
            if isinstance(self.models.outcome, Exception):
                raise self.models.outcome
            return self.models.outcome
        finally:
            with self._guard:
                self.active -= 1


class Exchange:
    """One request, sent as an ASGI server would, and its response."""

    def __init__(
        self,
        app: FastAPI,
        chunks: Sequence[bytes] = (PNG,),
        *,
        path: str = "/embeddings",
        method: str = "POST",
        query: str = "variant=S",
        content_type: str = "image/png",
        declared: int | None = None,
        held: bool = False,
    ) -> None:
        self.chunks = list(chunks)
        # Calls of receive(): 0 means that the service did not ask for the body
        self.asked = 0
        self.sent: list[Message] = []
        self._arrived = asyncio.Event()
        self._gone = asyncio.Event()
        if not held:
            self._arrived.set()
        headers = [(b"host", b"testserver"), (b"content-type", content_type.encode())]
        if declared is None:
            headers.append((b"transfer-encoding", b"chunked"))
        else:
            headers.append((b"content-length", str(declared).encode()))
        scope: Scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": method,
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "root_path": "",
            "query_string": query.encode(),
            "headers": headers,
            "client": ("testclient", 50000),
            "server": ("testserver", 80),
            "state": {},
        }

        async def call() -> None:
            await app(scope, self._receive, self._send)

        self.task = asyncio.create_task(call())

    async def _receive(self) -> Message:
        self.asked += 1
        await self._arrived.wait()
        if not self.chunks:
            await self._gone.wait()
        if self._gone.is_set():
            return {"type": "http.disconnect"}
        body = self.chunks.pop(0)
        return {"type": "http.request", "body": body, "more_body": bool(self.chunks)}

    async def _send(self, message: Message) -> None:
        self.sent.append(message)

    def deliver_body(self) -> None:
        self._arrived.set()

    def disconnect(self) -> None:
        self._gone.set()
        self._arrived.set()

    async def end(self) -> None:
        """Wait until the service is done with the request, however it ends."""
        done, _ = await asyncio.wait([self.task], timeout=STUCK_SECONDS)
        assert done, "the request hangs"

    async def status(self) -> int:
        await self.end()
        if not self.sent:
            self.task.result()
        status: int = self.sent[0]["status"]
        return status

    @property
    def headers(self) -> dict[str, str]:
        return {name.decode().lower(): value.decode() for name, value in self.sent[0]["headers"]}

    @property
    def body(self) -> bytes:
        return b"".join(message.get("body", b"") for message in self.sent[1:])


class Service:
    """A started service with ``pool`` embedders and room for ``waiting`` more requests."""

    def __init__(self, app: FastAPI, models: Models, pool: int, waiting: int) -> None:
        self.app = app
        self.models = models
        self.pool = pool
        self.waiting = waiting

    def send(self, chunks: Sequence[bytes] = (PNG,), **options: Any) -> Exchange:
        return Exchange(self.app, chunks, **options)

    async def fill(self) -> list[Exchange]:
        """Take every place: the embedders work, the other requests wait for one."""
        self.models.close()
        admitted = [self.send() for _ in range(self.pool + self.waiting)]
        await until(lambda: not any(exchange.chunks for exchange in admitted))
        await until(lambda: self.models.active == self.pool)
        return admitted

    async def assert_nothing_is_lost(self) -> None:
        """Every place and every embedder can be used, and not one more."""
        admitted = await self.fill()
        await assert_rejected_unread(self.send())
        self.models.open()
        assert [await exchange.status() for exchange in admitted] == [200] * len(admitted)
        assert self.models.peak_of_one == 1


@asynccontextmanager
async def serving(
    directory: Path, *, pool: int = 1, waiting: int = 1, wait: float = 60, **limits: Any
) -> AsyncIterator[Service]:
    models = Models()
    settings = Settings(
        model_directory=directory,
        model_pool_size=pool,
        max_waiting_requests=waiting,
        max_model_wait_seconds=wait,
        **limits,
    )
    app = create_app(settings, models.load)
    async with app.router.lifespan_context(app):
        try:
            yield Service(app, models, pool, waiting)
        finally:
            models.open()


def run(test: Coroutine[Any, Any, None]) -> None:
    """Run an asynchronous test; a hang is a failure."""

    async def limited() -> None:
        async with asyncio.timeout(TEST_SECONDS):
            await test

    asyncio.run(limited())


async def until(condition: Callable[[], bool]) -> None:
    async with asyncio.timeout(STUCK_SECONDS):
        while not condition():
            await asyncio.sleep(0.002)


async def assert_problem(exchange: Exchange, status: int, name: str) -> Problem:
    assert await exchange.status() == status, exchange.body
    assert exchange.headers["content-type"].split(";")[0] == MEDIA_TYPE
    problem = Problem.model_validate(json.loads(exchange.body))
    assert problem.status == status
    assert problem.type == TYPE_PREFIX + name
    return problem


async def assert_overloaded(exchange: Exchange) -> Problem:
    problem = await assert_problem(exchange, 503, "overloaded")
    assert exchange.headers["retry-after"] == "1"
    return problem


async def assert_rejected_unread(exchange: Exchange) -> Problem:
    problem = await assert_overloaded(exchange)
    assert exchange.asked == 0, "the body of a rejected request was read"
    return problem


# The pool


@pytest.mark.parametrize("size", [1, 2, 3])
def test_one_embedder_is_loaded_at_start_for_each_place_in_the_pool(
    tmp_path: Path, size: int
) -> None:
    models = Models()
    settings = Settings(model_directory=tmp_path, model_pool_size=size)
    app = create_app(settings, models.load)
    assert models.loaded_with == []

    with TestClient(app):
        assert models.loaded_with == [settings] * size


def test_service_does_not_start_when_a_later_embedder_cannot_be_loaded(tmp_path: Path) -> None:
    models = Models()

    def load(settings: Settings) -> HeldEmbedder:
        if models.embedders:
            raise OSError("second")
        return models.load(settings)

    with (
        pytest.raises(OSError, match="second"),
        TestClient(create_app(Settings(model_directory=tmp_path), load)),
    ):
        pass


def test_more_requests_than_embedders_never_share_one(tmp_path: Path) -> None:
    async def test() -> None:
        async with serving(tmp_path, pool=3, waiting=9) as service:
            for _ in range(3):
                admitted = await service.fill()
                service.models.open()
                assert [await exchange.status() for exchange in admitted] == [200] * 12
            assert service.models.calls == 36
            assert service.models.peak_of_one == 1

    run(test())


def test_request_that_is_still_sending_its_body_holds_no_embedder(tmp_path: Path) -> None:
    async def test() -> None:
        async with serving(tmp_path, pool=1, waiting=1) as service:
            slow = service.send(held=True)
            await until(lambda: slow.asked > 0)
            assert await service.send().status() == 200
            slow.deliver_body()
            assert await slow.status() == 200

    run(test())


# The number of requests


@pytest.mark.parametrize(("pool", "waiting"), [(1, 0), (2, 0), (1, 1), (2, 4)])
def test_request_above_the_limit_is_rejected_at_once_and_unread(
    tmp_path: Path, pool: int, waiting: int
) -> None:
    async def test() -> None:
        async with serving(tmp_path, pool=pool, waiting=waiting) as service:
            admitted = await service.fill()
            # Twice: a rejection must not free a place
            await assert_rejected_unread(service.send())
            await assert_rejected_unread(service.send(declared=len(PNG)))
            assert not any(exchange.sent for exchange in admitted)

            service.models.open()
            assert [await exchange.status() for exchange in admitted] == [200] * len(admitted)
            assert service.models.calls == len(admitted)
            await service.assert_nothing_is_lost()

    run(test())


def test_default_limits_admit_six_requests(tmp_path: Path) -> None:
    async def test() -> None:
        models = Models()
        app = create_app(Settings(model_directory=tmp_path), models.load)
        async with app.router.lifespan_context(app):
            service = Service(app, models, pool=2, waiting=4)
            # Bodies that do not arrive keep this away from the default limit of the wait
            admitted = [service.send(held=True) for _ in range(6)]
            await until(lambda: all(exchange.asked for exchange in admitted))
            await assert_rejected_unread(service.send())
            for exchange in admitted:
                exchange.deliver_body()
            assert [await exchange.status() for exchange in admitted] == [200] * 6

    run(test())


def test_requests_that_send_their_body_count_while_the_embedders_are_free(tmp_path: Path) -> None:
    async def test() -> None:
        async with serving(tmp_path, pool=1, waiting=2) as service:
            sending = [service.send(held=True) for _ in range(3)]
            await until(lambda: all(exchange.asked for exchange in sending))
            assert service.models.calls == 0
            await assert_rejected_unread(service.send())

            sending[0].deliver_body()
            assert await sending[0].status() == 200
            replacement = service.send()
            assert await replacement.status() == 200
            for exchange in sending[1:]:
                exchange.deliver_body()
                assert await exchange.status() == 200

    run(test())


def test_health_answers_while_many_requests_wait(tmp_path: Path) -> None:
    async def test() -> None:
        # More than the 40 worker threads that AnyIO allows by default
        async with serving(tmp_path, pool=1, waiting=50) as service:
            admitted = await service.fill()
            health = service.send((b"",), path="/health", method="GET", query="")
            assert await health.status() == 200
            service.models.open()
            for exchange in admitted:
                assert await exchange.status() == 200

    run(test())


# The time of the wait


def test_request_that_gets_no_embedder_in_time_is_rejected(tmp_path: Path) -> None:
    async def test() -> None:
        async with serving(tmp_path, pool=1, waiting=1, wait=0.8) as service:
            service.models.close()
            working = service.send()
            await until(lambda: service.models.active == 1)

            start = time.monotonic()
            late = service.send()
            await until(lambda: not late.chunks)
            at_once = await assert_rejected_unread(service.send())
            in_the_end = await assert_overloaded(late)
            waited = time.monotonic() - start
            assert 0.78 <= waited < 1.8
            assert at_once.title == in_the_end.title

            # The place of the rejected request is free, the embedder is not
            following = service.send()
            await until(lambda: not following.chunks)
            service.models.open()
            assert await working.status() == 200
            assert await following.status() == 200
            assert service.models.calls == 2
            await service.assert_nothing_is_lost()

    run(test())


def test_time_of_sending_the_body_does_not_count(tmp_path: Path) -> None:
    async def test() -> None:
        async with serving(tmp_path, pool=2, waiting=1, wait=1) as service:
            service.models.close()
            working = [service.send(), service.send()]
            await until(lambda: service.models.active == 2)
            slow = service.send(held=True)
            await asyncio.sleep(1.3)
            slow.deliver_body()
            await asyncio.sleep(0.2)
            assert slow.sent == []
            service.models.open()
            assert await slow.status() == 200
            assert [await exchange.status() for exchange in working] == [200, 200]

    run(test())


def test_time_of_the_computation_does_not_count(tmp_path: Path) -> None:
    async def test() -> None:
        async with serving(tmp_path, pool=1, waiting=0, wait=0.1) as service:
            service.models.close()
            working = service.send()
            await until(lambda: service.models.active == 1)
            await asyncio.sleep(0.4)
            service.models.open()
            assert await working.status() == 200

    run(test())


# The order of errors

LIMIT = len(PNG)
OVER_THE_LIMIT = (PNG, b"\0")


@pytest.mark.parametrize("full", [False, True], ids=["free", "full"])
@pytest.mark.parametrize(
    ("options", "status", "name"),
    [
        pytest.param(
            {"query": "variant=K", "content_type": "text/plain", "declared": LIMIT + 1},
            422,
            "invalid-request",
            id="parameter-before-all",
        ),
        pytest.param(
            {"content_type": "text/plain", "declared": LIMIT + 1},
            415,
            "unsupported-image",
            id="content-type-before-size",
        ),
        pytest.param({"declared": LIMIT + 1}, 413, "request-too-large", id="declared-size"),
    ],
)
def test_errors_of_the_head_come_before_a_full_service(
    tmp_path: Path, full: bool, options: dict[str, Any], status: int, name: str
) -> None:
    async def test() -> None:
        async with serving(tmp_path, max_request_bytes=LIMIT) as service:
            admitted = await service.fill() if full else []
            for _ in range(3):
                exchange = service.send(OVER_THE_LIMIT, **options)
                await assert_problem(exchange, status, name)
                assert exchange.asked == 0
            if full:
                # Such a request frees no place of another one
                await assert_rejected_unread(service.send())
            service.models.open()
            for exchange in admitted:
                assert await exchange.status() == 200
            await service.assert_nothing_is_lost()

    run(test())


@pytest.mark.parametrize(
    ("chunks", "declared"),
    [
        pytest.param(OVER_THE_LIMIT, None, id="too-many-bytes"),
        pytest.param((PNG,), LIMIT, id="declared-size-at-the-limit"),
        pytest.param((DAMAGED_PNG,), None, id="damaged-image"),
    ],
)
def test_full_service_comes_before_errors_of_the_body(
    tmp_path: Path, chunks: Sequence[bytes], declared: int | None
) -> None:
    async def test() -> None:
        async with serving(tmp_path, max_request_bytes=LIMIT) as service:
            await service.fill()
            await assert_rejected_unread(service.send(chunks, declared=declared))

    run(test())


def test_too_many_bytes_are_an_error_without_waiting_for_an_embedder(tmp_path: Path) -> None:
    async def test() -> None:
        async with serving(tmp_path, max_request_bytes=LIMIT) as service:
            service.models.close()
            working = service.send()
            await until(lambda: service.models.active == 1)
            await assert_problem(service.send(OVER_THE_LIMIT), 413, "request-too-large")
            service.models.open()
            assert await working.status() == 200

    run(test())


@pytest.mark.parametrize("content", [DAMAGED_PNG, b"GIF89a"], ids=["damaged", "unsupported"])
def test_end_of_the_wait_comes_before_errors_of_the_image(tmp_path: Path, content: bytes) -> None:
    async def test() -> None:
        async with serving(tmp_path, wait=0.2) as service:
            service.models.close()
            working = service.send()
            await until(lambda: service.models.active == 1)
            await assert_overloaded(service.send((content,)))
            service.models.open()
            assert await working.status() == 200

    run(test())


# Places and embedders return


@pytest.mark.parametrize(
    ("chunks", "outcome", "status"),
    [
        pytest.param((PNG,), RESULT, 200, id="success"),
        pytest.param((PNG,), NoFaceError(), 422, id="no-face"),
        pytest.param((PNG,), RuntimeError("unexpected"), 500, id="unexpected-error"),
        pytest.param((PNG,), INVALID_RESULT, 500, id="error-after-the-analysis"),
        pytest.param((DAMAGED_PNG,), RESULT, 400, id="damaged-image"),
        pytest.param((b"GIF89a",), RESULT, 415, id="unsupported-image"),
        pytest.param(OVER_THE_LIMIT, RESULT, 413, id="too-many-bytes"),
    ],
)
def test_nothing_is_lost_after_a_request(
    tmp_path: Path, chunks: Sequence[bytes], outcome: FaceEmbedding | Exception, status: int
) -> None:
    async def test() -> None:
        async with serving(tmp_path, pool=2, waiting=1, max_request_bytes=LIMIT) as service:
            service.models.outcome = outcome
            # More often than there are places
            for _ in range(5):
                assert await service.send(chunks).status() == status
            service.models.outcome = RESULT
            await service.assert_nothing_is_lost()

    run(test())


def leave_by_disconnect(exchange: Exchange) -> None:
    exchange.disconnect()


def leave_by_cancellation(exchange: Exchange) -> None:
    exchange.task.cancel()


LEAVE = pytest.mark.parametrize(
    "leave", [leave_by_disconnect, leave_by_cancellation], ids=["disconnect", "cancellation"]
)


@LEAVE
def test_nothing_is_lost_when_a_client_leaves_while_sending(
    tmp_path: Path, leave: Callable[[Exchange], None]
) -> None:
    async def test() -> None:
        async with serving(tmp_path, pool=1, waiting=1) as service:
            sending = [service.send(held=True) for _ in range(2)]
            await until(lambda: all(exchange.asked for exchange in sending))
            for exchange in sending:
                leave(exchange)
                await exchange.end()
            assert service.models.calls == 0
            await service.assert_nothing_is_lost()

    run(test())


@LEAVE
def test_nothing_is_lost_when_a_client_leaves_while_waiting(
    tmp_path: Path, leave: Callable[[Exchange], None]
) -> None:
    async def test() -> None:
        async with serving(tmp_path, pool=1, waiting=1) as service:
            service.models.close()
            working = service.send()
            await until(lambda: service.models.active == 1)
            waiting = service.send()
            await until(lambda: not waiting.chunks)
            await asyncio.sleep(0.05)
            leave(waiting)
            await asyncio.sleep(0.05)
            service.models.open()
            await waiting.end()
            assert await working.status() == 200
            await service.assert_nothing_is_lost()

    run(test())


@LEAVE
def test_embedder_of_a_client_that_left_is_not_lent_before_the_analysis_ends(
    tmp_path: Path, leave: Callable[[Exchange], None]
) -> None:
    async def test() -> None:
        async with serving(tmp_path, pool=1, waiting=1) as service:
            service.models.close()
            left = service.send()
            await until(lambda: service.models.active == 1)
            following = service.send()
            await until(lambda: not following.chunks)
            leave(left)
            await asyncio.sleep(0.1)
            assert service.models.calls == 1, "the embedder still works for the first request"

            service.models.let_current_finish()
            await until(lambda: service.models.calls == 2)
            service.models.open()
            assert await following.status() == 200
            await left.end()
            await service.assert_nothing_is_lost()

    run(test())


# Settings from the environment


@pytest.fixture
def environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    monkeypatch.setenv("BIOMETRIC_MODEL_DIRECTORY", str(tmp_path))
    return monkeypatch


def test_limits_of_the_environment_are_used(
    environment: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    models = Models()
    environment.setattr(
        FaceEmbedder, "load", lambda *_, **__: models.load(Settings(model_directory=tmp_path))
    )
    environment.setenv("BIOMETRIC_MODEL_POOL_SIZE", "1")
    environment.setenv("BIOMETRIC_MAX_WAITING_REQUESTS", "1")
    environment.setenv("BIOMETRIC_MAX_MODEL_WAIT_SECONDS", "0.8")

    async def test() -> None:
        app = create_app()
        async with app.router.lifespan_context(app):
            assert len(models.embedders) == 1
            service = Service(app, models, pool=1, waiting=1)
            start = time.monotonic()
            working, late = await service.fill()
            await assert_rejected_unread(service.send())
            # Either of the two may have the embedder
            await until(lambda: working.task.done() or late.task.done())
            assert time.monotonic() - start < 1.8
            models.open()
            assert sorted([await working.status(), await late.status()]) == [200, 503]

    run(test())


@pytest.mark.parametrize(
    "name",
    [
        "BIOMETRIC_MODEL_POOL_SIZE",
        "BIOMETRIC_MAX_WAITING_REQUESTS",
        "BIOMETRIC_MAX_MODEL_WAIT_SECONDS",
    ],
)
@pytest.mark.parametrize("value", ["", "-1", "many"])
def test_service_does_not_start_with_an_invalid_limit(
    environment: pytest.MonkeyPatch, name: str, value: str
) -> None:
    models = Models()
    environment.setenv(name, value)

    with pytest.raises(ValueError), TestClient(create_app(None, models.load)):  # noqa: PT011
        pass
    assert models.embedders == []
