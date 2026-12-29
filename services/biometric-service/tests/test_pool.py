"""ModelPool: places, exclusive models, order, the limit of the wait, errors and cancellation."""

import asyncio
import threading
import time
from collections.abc import Callable, Coroutine
from contextlib import AbstractContextManager
from typing import Any

import pytest

from biometric_service.pool import ModelPool, PoolBusyError

# Limits of a test that hangs. No passing test comes near them.
TEST_SECONDS = 20
STUCK_SECONDS = 5


class FakeModel:
    """Counts how many computations use it at the same time."""

    def __init__(self) -> None:
        self.active = 0
        self.peak = 0
        self.uses = 0
        self._guard = threading.Lock()

    def __enter__(self) -> None:
        with self._guard:
            self.uses += 1
            self.active += 1
            self.peak = max(self.peak, self.active)

    def __exit__(self, *_: object) -> None:
        with self._guard:
            self.active -= 1


class Blocking:
    """A computation that holds its model until ``release``."""

    def __init__(self, error: Exception | None = None) -> None:
        self.started = threading.Event()
        self.released = threading.Event()
        self.ended = threading.Event()
        self.error = error

    def __call__(self, model: FakeModel) -> str:
        with model:
            self.started.set()
            in_time = self.released.wait(STUCK_SECONDS)
        self.ended.set()
        if self.error is not None:
            raise self.error
        return "released" if in_time else "stuck"

    def release(self) -> None:
        self.released.set()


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


async def settle() -> None:
    """Let the tasks on the loop go as far as they can."""
    for _ in range(20):
        await asyncio.sleep(0)


def pool_of(
    *models: FakeModel, max_waiting: int = 8, max_wait_seconds: float = STUCK_SECONDS
) -> ModelPool[FakeModel]:
    return ModelPool(models, max_waiting=max_waiting, max_wait_seconds=max_wait_seconds)


async def borrow[Result](
    pool: ModelPool[FakeModel], compute: Callable[[FakeModel], Result]
) -> Result:
    """What a request does: take a place, then run."""
    with pool.admit():
        return await pool.run(compute)


async def assert_all_free(pool: ModelPool[FakeModel], count: int) -> None:
    """All ``count`` models can be lent at the same time, each to one computation."""
    met = threading.Barrier(count)

    def meet(model: FakeModel) -> FakeModel:
        with model:
            met.wait(STUCK_SECONDS)
        return model

    lent = await asyncio.gather(*(borrow(pool, meet) for _ in range(count)))
    assert len({id(model) for model in lent}) == count


# Places


@pytest.mark.parametrize("models", [1, 2, 3])
@pytest.mark.parametrize("max_waiting", [0, 1, 4])
def test_places_are_the_models_and_the_waiting_limit(models: int, max_waiting: int) -> None:
    async def test() -> None:
        pool = pool_of(*(FakeModel() for _ in range(models)), max_waiting=max_waiting)
        held: list[AbstractContextManager[None]] = []
        for _ in range(models + max_waiting):
            place = pool.admit()
            place.__enter__()
            held.append(place)

        # Twice: a rejected request must not free the place of another one
        for _ in range(2):
            with pytest.raises(PoolBusyError), pool.admit():
                pytest.fail("admitted above the limit")

        held.pop().__exit__(None, None, None)
        with pool.admit(), pytest.raises(PoolBusyError), pool.admit():
            pytest.fail("one free place was given twice")
        for remaining in held:
            remaining.__exit__(None, None, None)

    run(test())


def test_place_is_free_again_after_an_error() -> None:
    async def test() -> None:
        pool = pool_of(FakeModel(), max_waiting=0)
        for _ in range(3):
            with pytest.raises(LookupError, match="mine"), pool.admit():
                raise LookupError("mine")
        with pool.admit():
            pass

    run(test())


def test_place_is_free_again_after_a_cancellation() -> None:
    async def test() -> None:
        pool = pool_of(FakeModel(), max_waiting=0)

        async def hold() -> None:
            with pool.admit():
                await asyncio.Event().wait()

        task = asyncio.create_task(hold())
        await settle()
        with pytest.raises(PoolBusyError), pool.admit():
            pytest.fail("the place is taken")
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        with pool.admit():
            pass

    run(test())


# Computation


def test_result_comes_from_a_worker_thread_with_a_model_of_the_pool() -> None:
    async def test() -> None:
        model = FakeModel()
        lent, thread = await borrow(pool_of(model), lambda lent: (lent, threading.get_ident()))
        assert lent is model
        assert thread != threading.get_ident()

    run(test())


def test_more_computations_than_models_never_share_one() -> None:
    async def test() -> None:
        models = [FakeModel() for _ in range(3)]
        pool = pool_of(*models, max_waiting=27)

        def compute(model: FakeModel) -> None:
            with model:
                time.sleep(0.005)

        await asyncio.gather(*(borrow(pool, compute) for _ in range(30)))
        assert sum(model.uses for model in models) == 30
        assert max(model.peak for model in models) == 1
        await assert_all_free(pool, 3)

    run(test())


def test_all_models_work_at_the_same_time() -> None:
    run(assert_all_free(pool_of(*(FakeModel() for _ in range(3)), max_waiting=0), 3))


def test_models_are_lent_in_the_order_of_asking() -> None:
    async def test() -> None:
        pool = pool_of(FakeModel())
        first = Blocking()
        holder = asyncio.create_task(borrow(pool, first))
        await until(first.started.is_set)
        order: list[int] = []

        async def ask(number: int) -> None:
            await borrow(pool, lambda _: order.append(number))

        waiting = []
        for number in range(6):
            waiting.append(asyncio.create_task(ask(number)))
            await settle()
        first.release()
        await asyncio.gather(holder, *waiting)
        assert order == list(range(6))

    run(test())


@pytest.mark.parametrize(
    "error",
    [
        ValueError("mine"),
        # The kinds that a pool may use itself for the end of the wait
        TimeoutError("mine"),
        asyncio.QueueEmpty("mine"),
    ],
    ids=lambda error: type(error).__name__,
)
def test_error_of_the_computation_is_passed_on_and_the_model_returns(error: Exception) -> None:
    async def test() -> None:
        pool = pool_of(FakeModel(), FakeModel())

        def fail(_: FakeModel) -> None:
            raise error

        for _ in range(3):
            with pytest.raises(type(error), match="mine"):
                await borrow(pool, fail)
        await assert_all_free(pool, 2)

    run(test())


# The limit of the wait


def test_wait_ends_with_busy_after_the_limit() -> None:
    async def test() -> None:
        pool = pool_of(FakeModel(), max_wait_seconds=0.3)
        blocking = Blocking()
        holder = asyncio.create_task(borrow(pool, blocking))
        await until(blocking.started.is_set)

        used: list[FakeModel] = []
        start = time.monotonic()
        with pytest.raises(PoolBusyError):
            await borrow(pool, used.append)
        waited = time.monotonic() - start
        assert 0.28 <= waited < 1.5

        blocking.release()
        assert await holder == "released"
        # The model does not go to the request that gave up
        await assert_all_free(pool, 1)
        assert used == []

    run(test())


def test_model_that_is_free_before_the_limit_is_lent() -> None:
    async def test() -> None:
        pool = pool_of(FakeModel(), max_wait_seconds=1)
        blocking = Blocking()
        holder = asyncio.create_task(borrow(pool, blocking))
        await until(blocking.started.is_set)
        waiting = asyncio.create_task(borrow(pool, lambda _: "lent"))
        await asyncio.sleep(0.3)
        assert not waiting.done()
        blocking.release()
        assert await waiting == "lent"
        await holder

    run(test())


def test_time_of_the_computation_does_not_count() -> None:
    async def test() -> None:
        pool = pool_of(FakeModel(), max_wait_seconds=0.1)
        blocking = Blocking()
        task = asyncio.create_task(borrow(pool, blocking))
        await asyncio.sleep(0.4)
        blocking.release()
        assert await task == "released"

    run(test())


# Cancellation


def test_cancelled_wait_leaves_the_model_to_the_next_request() -> None:
    async def test() -> None:
        pool = pool_of(FakeModel())
        blocking = Blocking()
        holder = asyncio.create_task(borrow(pool, blocking))
        await until(blocking.started.is_set)
        used: list[str] = []
        cancelled = asyncio.create_task(borrow(pool, lambda _: used.append("cancelled")))
        await settle()
        following = asyncio.create_task(borrow(pool, lambda _: used.append("following")))
        await settle()

        cancelled.cancel()
        with pytest.raises(asyncio.CancelledError):
            await cancelled
        blocking.release()
        await asyncio.gather(holder, following)
        assert used == ["following"]
        await assert_all_free(pool, 1)

    run(test())


@pytest.mark.parametrize("steps", range(12))
def test_model_is_not_lost_when_the_wait_is_cancelled_as_it_becomes_free(steps: int) -> None:
    async def test() -> None:
        pool = pool_of(FakeModel())
        blocking = Blocking()
        holder = asyncio.create_task(borrow(pool, blocking))
        await until(blocking.started.is_set)
        waiting = asyncio.create_task(borrow(pool, lambda _: None))
        await settle()

        blocking.release()
        # Blocks the loop on purpose: the end of the thread is queued, not handled yet
        time.sleep(0.02)  # noqa: ASYNC251
        for _ in range(steps):
            await asyncio.sleep(0)
        waiting.cancel()
        await asyncio.gather(holder, waiting, return_exceptions=True)
        await assert_all_free(pool, 1)

    run(test())


def test_model_is_not_lost_when_the_wait_ends_as_it_becomes_free() -> None:
    async def test() -> None:
        pool = pool_of(FakeModel(), max_wait_seconds=0.05)
        blocking = Blocking()
        holder = asyncio.create_task(borrow(pool, blocking))
        await until(blocking.started.is_set)
        waiting = asyncio.create_task(borrow(pool, lambda _: "lent"))
        await settle()

        blocking.release()
        # Blocks the loop on purpose: the free model and the end of the wait are handled together
        time.sleep(0.1)  # noqa: ASYNC251
        [outcome] = await asyncio.gather(waiting, return_exceptions=True)
        assert outcome == "lent" or isinstance(outcome, PoolBusyError)
        await holder
        await assert_all_free(pool, 1)

    run(test())


@pytest.mark.parametrize("error", [None, ValueError("late")], ids=["result", "error"])
def test_model_of_a_cancelled_computation_returns_only_when_the_thread_ends(
    error: Exception | None,
) -> None:
    async def test() -> None:
        model = FakeModel()
        pool = pool_of(model)
        blocking = Blocking(error)
        cancelled = asyncio.create_task(borrow(pool, blocking))
        await until(blocking.started.is_set)
        cancelled.cancel()
        await settle()

        ended_before: list[bool] = []

        def compute(lent: FakeModel) -> None:
            with lent:
                ended_before.append(blocking.ended.is_set())

        following = asyncio.create_task(borrow(pool, compute))
        await asyncio.sleep(0.1)
        assert not following.done()
        assert ended_before == []

        blocking.release()
        await following
        assert ended_before == [True]
        assert model.peak == 1
        with pytest.raises(asyncio.CancelledError):
            await cancelled
        await assert_all_free(pool, 1)

    run(test())
