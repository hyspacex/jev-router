"""The pool itself. The specification is docs/pool.md."""

from __future__ import annotations

import asyncio
import collections
import contextlib
from typing import Any, Awaitable, Callable

from poolkit.errors import PoolClosed, PoolTimeout

Factory = Callable[[], Awaitable[Any]]
Check = Callable[[Any], bool]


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
        try:
            return await asyncio.wait_for(self._acquire(), timeout)
        except TimeoutError:
            raise PoolTimeout("timed out") from None

    async def _acquire(self) -> Any:
        while True:
            if self._closed:
                raise PoolClosed("pool is closed")
            if self._idle:
                conn = self._idle.pop()
                self._in_use.add(id(conn))
                return conn
            if self._size < self._max_size:
                return await self._open()
            waiter = asyncio.get_running_loop().create_future()
            self._waiters.append(waiter)
            try:
                await waiter
            except asyncio.CancelledError:
                if waiter.done() and not waiter.cancelled():
                    self._wake_one()
                raise
            finally:
                with contextlib.suppress(ValueError):
                    self._waiters.remove(waiter)

    async def _open(self) -> Any:
        self._size += 1
        try:
            conn = await self._factory()
        except BaseException:
            self._size -= 1
            self._wake_one()
            raise
        self._created += 1
        if self._closed:
            self._size -= 1
            conn.close()
            raise PoolClosed("pool closed while the connection was opening")
        self._in_use.add(id(conn))
        return conn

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
            self._wake_one()
            return
        self._idle.append(conn)
        self._wake_one()

    def _wake_one(self) -> None:
        while self._waiters:
            waiter = self._waiters.popleft()
            if not waiter.done():
                waiter.set_result(None)
                return

    @contextlib.asynccontextmanager
    async def connection(self, timeout=None):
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
