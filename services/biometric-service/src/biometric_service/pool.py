"""A pool of models with a limited number of waiting requests and a limited waiting time.

All methods are called on one event loop; only the computation runs in a worker thread.
"""

import asyncio
from collections import deque
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager

from fastapi.concurrency import run_in_threadpool


class PoolBusyError(Exception):
    """There is no place for the request, or no model became free in time."""


class WaitExpiredError(PoolBusyError):
    """No model became free in time."""


class ModelPool[Model]:
    """Lends each model to one computation at a time.

    At most ``len(models) + max_waiting`` requests are admitted at once. ``max_waiting`` is 0 or
    more; 0 means that no request waits for a model. ``max_wait_seconds`` is more than 0.
    """

    def __init__(
        self, models: Sequence[Model], *, max_waiting: int, max_wait_seconds: float
    ) -> None:
        self._free = deque(models)
        # Counts the free models. A semaphore, because it serves waiting requests in order
        self._available = asyncio.Semaphore(len(models))
        self._places = len(models) + max_waiting
        self._max_wait_seconds = max_wait_seconds

    @contextmanager
    def admit(self) -> Iterator[None]:
        """Hold a place for one request; raise ``PoolBusyError`` at once when all are taken.

        The place is free again when the block ends, also with an error or a cancellation.
        """
        if self._places == 0:
            raise PoolBusyError
        self._places -= 1
        try:
            yield
        finally:
            self._places += 1

    async def run[Result](self, compute: Callable[[Model], Result]) -> Result:
        """Borrow a model, call ``compute`` with it in a worker thread and return the result.

        Call it inside ``admit``. Requests get models in the order in which they asked. Raises
        ``WaitExpiredError`` when no model becomes free within ``max_wait_seconds``; the time of the
        computation does not count. An error of ``compute`` is passed on.

        The model goes back to the pool when the computation has ended, also with an error. When
        the caller is cancelled during the computation, the thread cannot be stopped, so the model
        goes back only after the thread has finished.
        """
        try:
            async with asyncio.timeout(self._max_wait_seconds):
                await self._available.acquire()
        except TimeoutError:
            raise WaitExpiredError from None
        model = self._free.popleft()

        def give_back(work: asyncio.Future[Result]) -> None:
            self._free.append(model)
            self._available.release()
            # Marks the error as seen; otherwise asyncio logs it when the caller was cancelled
            if not work.cancelled():
                work.exception()

        # A task of its own, so that cancelling the caller does not give the model back too early
        work = asyncio.ensure_future(run_in_threadpool(compute, model))
        work.add_done_callback(give_back)
        return await asyncio.shield(work)
