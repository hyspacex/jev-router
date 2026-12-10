"""The pool itself. The specification is docs/pool.md."""

from __future__ import annotations

import asyncio
import collections
import contextlib
from typing import Any, Awaitable, Callable

from poolkit.errors import PoolClosed, PoolTimeout

Factory = Callable[[], Awaitable[Any]]
Check = Callable[[Any], bool]

# What a waiter's future resolves to: a connection, or permission to open one
# in a slot that has already been reserved for it.
_SLOT = object()


class Pool:
    def __init__(self, factory: Factory, *, max_size: int, check: Check | None = None) -> None:
        if max_size < 1:
            raise ValueError("max_size must be at least 1")
        self._factory = factory
        self._max_size = max_size
        self._check = check
        self._idle: list[Any] = []
        self._in_use: set[int] = set()
        self._size = 0
        self._waiters: collections.deque[asyncio.Future] = collections.deque()
        self._closed = False
        self._created = 0
        self._discarded = 0

    @property
    def max_size(self) -> int:
        return self._max_size

    @property
    def closed(self) -> bool:
        return self._closed

    async def acquire(self, timeout: float | None = None) -> Any:
        """Check out a connection. See docs/pool.md, "Acquiring"."""
        if self._closed:
            raise PoolClosed("pool is closed")
        if not self._live_waiters():
            if self._idle:
                conn = self._idle.pop()
                self._in_use.add(id(conn))
                return conn
            if self._size < self._max_size:
                self._size += 1
                return await self._open()
        if timeout is not None and timeout <= 0:
            raise PoolTimeout("no connection available")

        waiter = asyncio.get_running_loop().create_future()
        self._waiters.append(waiter)
        try:
            if timeout is None:
                grant = await waiter
            else:
                async with asyncio.timeout(timeout):
                    grant = await waiter
        except BaseException as exc:
            self._abandon(waiter)
            if isinstance(exc, TimeoutError) and not isinstance(exc, PoolClosed):
                raise PoolTimeout(f"no connection within {timeout}s") from None
            raise
        if grant is _SLOT:
            return await self._open()
        self._in_use.add(id(grant))
        return grant

    def _live_waiters(self) -> bool:
        return any(not waiter.done() for waiter in self._waiters)

    def _abandon(self, waiter: asyncio.Future) -> None:
        """A waiter is leaving: drop it, and pass on anything it was handed."""
        with contextlib.suppress(ValueError):
            self._waiters.remove(waiter)
        if waiter.done() and not waiter.cancelled() and waiter.exception() is None:
            grant = waiter.result()
            if grant is _SLOT:
                self._size -= 1
            elif self._closed:
                self._size -= 1
                grant.close()
            else:
                self._idle.append(grant)
            self._dispatch()

    async def _open(self) -> Any:
        """Open a connection in a slot already counted in `_size`."""
        try:
            conn = await self._factory()
        except BaseException:
            self._size -= 1
            self._dispatch()
            raise
        self._created += 1
        if self._closed:
            self._size -= 1
            conn.close()
            raise PoolClosed("pool closed while the connection was opening")
        self._in_use.add(id(conn))
        return conn

    def _next_waiter(self) -> asyncio.Future | None:
        while self._waiters:
            waiter = self._waiters.popleft()
            if not waiter.done():
                return waiter
        return None

    def _dispatch(self) -> None:
        """Hand idle connections and free slots to the head of the queue."""
        if self._closed:
            return
        while self._waiters and (self._idle or self._size < self._max_size):
            waiter = self._next_waiter()
            if waiter is None:
                return
            if self._idle:
                waiter.set_result(self._idle.pop())
            else:
                self._size += 1
                waiter.set_result(_SLOT)

    def release(self, conn: Any) -> None:
        """Return a connection. See docs/pool.md, "Releasing"."""
        if id(conn) not in self._in_use:
            raise ValueError("connection is not checked out from this pool")
        self._in_use.discard(id(conn))
        if self._closed:
            self._size -= 1
            conn.close()
            return
        if getattr(conn, "closed", False) or (self._check is not None and not self._check(conn)):
            self._size -= 1
            self._discarded += 1
            conn.close()
        else:
            self._idle.append(conn)
        self._dispatch()

    @contextlib.asynccontextmanager
    async def connection(self, timeout: float | None = None):
        conn = await self.acquire(timeout)
        try:
            yield conn
        finally:
            self.release(conn)

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        while self._idle:
            self._size -= 1
            self._idle.pop().close()
        while self._waiters:
            waiter = self._waiters.popleft()
            if not waiter.done():
                waiter.set_exception(PoolClosed("pool is closed"))

    def stats(self) -> dict[str, int]:
        return {
            "size": self._size,
            "idle": len(self._idle),
            "in_use": len(self._in_use),
            "waiting": sum(1 for w in self._waiters if not w.done()),
            "created": self._created,
            "discarded": self._discarded,
        }
