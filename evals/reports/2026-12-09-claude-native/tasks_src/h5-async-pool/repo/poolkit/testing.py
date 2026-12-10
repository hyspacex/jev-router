"""Fakes for exercising the pool without a database."""

from __future__ import annotations

import asyncio
import itertools


class FakeConnection:
    _ids = itertools.count(1)

    def __init__(self) -> None:
        self.id = next(self._ids)
        self.closed = False
        self.broken = False
        self.queries: list[str] = []

    def close(self) -> None:
        self.closed = True

    async def execute(self, sql: str) -> str:
        if self.closed:
            raise RuntimeError("connection is closed")
        self.queries.append(sql)
        await asyncio.sleep(0)
        return f"ok:{self.id}"

    def __repr__(self) -> str:
        return f"<FakeConnection {self.id}{' closed' if self.closed else ''}>"


class FakeFactory:
    """An async factory that records what it opened.

    `fail_next(n)` makes the next `n` calls raise `ConnectionError`.
    `gate`, when set to an `asyncio.Event`, makes each call wait for it, so a
    test can hold a connection "mid-open".
    """

    def __init__(self) -> None:
        self.opened: list[FakeConnection] = []
        self.calls = 0
        self._failures = 0
        self.gate: asyncio.Event | None = None

    def fail_next(self, n: int = 1) -> None:
        self._failures += n

    async def __call__(self) -> FakeConnection:
        self.calls += 1
        if self.gate is not None:
            await self.gate.wait()
        await asyncio.sleep(0)
        if self._failures:
            self._failures -= 1
            raise ConnectionError("could not connect")
        conn = FakeConnection()
        self.opened.append(conn)
        return conn


async def settle(rounds: int = 20) -> None:
    """Let every ready task run until the loop is quiet (no real time passes)."""
    for _ in range(rounds):
        await asyncio.sleep(0)
