import asyncio

import pytest

from poolkit import Pool, PoolClosed
from poolkit.testing import FakeFactory, settle


def run(coro):
    return asyncio.run(coro)


def test_opens_lazily_and_reuses():
    async def main():
        factory = FakeFactory()
        pool = Pool(factory, max_size=2)
        a = await pool.acquire()
        pool.release(a)
        b = await pool.acquire()
        assert b is a
        assert factory.calls == 1
        pool.release(b)
        assert pool.stats() == {"size": 1, "idle": 1, "in_use": 0, "waiting": 0,
                                "created": 1, "discarded": 0}

    run(main())


def test_waits_when_full_and_is_handed_the_released_connection():
    async def main():
        pool = Pool(FakeFactory(), max_size=1)
        a = await pool.acquire()
        waiter = asyncio.create_task(pool.acquire())
        await settle()
        assert pool.stats()["waiting"] == 1
        pool.release(a)
        assert await waiter is a

    run(main())


def test_release_twice_is_an_error():
    async def main():
        pool = Pool(FakeFactory(), max_size=1)
        a = await pool.acquire()
        pool.release(a)
        with pytest.raises(ValueError):
            pool.release(a)

    run(main())


def test_close_fails_waiters():
    async def main():
        pool = Pool(FakeFactory(), max_size=1)
        a = await pool.acquire()
        waiter = asyncio.create_task(pool.acquire())
        await settle()
        await pool.close()
        with pytest.raises(PoolClosed):
            await waiter
        pool.release(a)
        assert a.closed

    run(main())
