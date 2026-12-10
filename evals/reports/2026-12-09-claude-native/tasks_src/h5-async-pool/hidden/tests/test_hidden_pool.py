import asyncio
import random

import pytest

from poolkit import Pool, PoolClosed, PoolTimeout
from poolkit.testing import FakeFactory, settle


def run(coro):
    async def guarded():
        # A hang is a failure, not a stuck test run.
        return await asyncio.wait_for(coro, 2)

    return asyncio.run(guarded())


def healthy(conn):
    return not conn.broken


def test_lifo_idle_and_stats():
    async def main():
        factory = FakeFactory()
        pool = Pool(factory, max_size=3)
        a = await pool.acquire()
        b = await pool.acquire()
        pool.release(a)
        pool.release(b)
        assert await pool.acquire() is b
        assert pool.stats() == {"size": 2, "idle": 1, "in_use": 1, "waiting": 0,
                                "created": 2, "discarded": 0}

    run(main())


def test_release_of_a_foreign_connection_is_an_error():
    async def main():
        pool = Pool(FakeFactory(), max_size=1)
        other = Pool(FakeFactory(), max_size=1)
        conn = await other.acquire()
        with pytest.raises(ValueError):
            pool.release(conn)

    run(main())


def test_timeout_zero():
    async def main():
        pool = Pool(FakeFactory(), max_size=1)
        a = await pool.acquire(timeout=0)          # a free slot: no waiting needed
        with pytest.raises(PoolTimeout):
            await pool.acquire(timeout=0)
        assert issubclass(PoolTimeout, TimeoutError)
        assert pool.stats()["waiting"] == 0
        pool.release(a)
        assert await pool.acquire(timeout=0) is a  # an idle connection

    run(main())


def test_timeout_expires_and_leaves_the_queue():
    async def main():
        pool = Pool(FakeFactory(), max_size=1)
        a = await pool.acquire()
        with pytest.raises(PoolTimeout):
            await pool.acquire(timeout=0.05)
        assert pool.stats()["waiting"] == 0
        pool.release(a)
        assert pool.stats()["idle"] == 1
        assert await pool.acquire(timeout=0.05) is a

    run(main())


def test_timeout_does_not_cover_opening():
    async def main():
        factory = FakeFactory()
        factory.gate = asyncio.Event()
        pool = Pool(factory, max_size=1)
        task = asyncio.create_task(pool.acquire(timeout=0.01))
        await asyncio.sleep(0.1)          # well past the timeout, factory still blocked
        factory.gate.set()
        conn = await task
        assert conn is factory.opened[0]

    run(main())


def test_waiters_are_served_in_arrival_order():
    async def main():
        pool = Pool(FakeFactory(), max_size=1)
        a = await pool.acquire()
        order = []

        async def worker(name):
            conn = await pool.acquire(timeout=5)
            order.append(name)
            await settle(2)
            pool.release(conn)

        tasks = []
        for name in ("w1", "w2", "w3", "w4"):
            tasks.append(asyncio.create_task(worker(name)))
            await settle()
        pool.release(a)
        await asyncio.gather(*tasks)
        assert order == ["w1", "w2", "w3", "w4"]

    run(main())


def test_no_barging_after_release():
    async def main():
        pool = Pool(FakeFactory(), max_size=1)
        a = await pool.acquire()
        waiter = asyncio.create_task(pool.acquire())
        await settle()
        pool.release(a)
        # The waiter has not run yet, but the connection is already its.
        with pytest.raises(PoolTimeout):
            await pool.acquire(timeout=0)
        late = asyncio.create_task(pool.acquire())
        await settle()
        assert waiter.done() and waiter.result() is a
        assert not late.done()
        pool.release(a)
        assert await late is a

    run(main())


def test_no_barging_by_a_caller_that_runs_first():
    async def main():
        loop = asyncio.get_running_loop()
        pool = Pool(FakeFactory(), max_size=1)
        a = await pool.acquire()
        waiter = asyncio.create_task(pool.acquire())
        await settle()
        pool.release(a)
        # An eager task runs synchronously up to its first suspension, so it
        # reaches the pool before the waiter has been scheduled.
        eager = asyncio.eager_task_factory(loop, pool.acquire())
        assert not eager.done()
        assert await waiter is a
        pool.release(a)
        assert await eager is a

    run(main())


def test_no_barging_for_a_freed_slot():
    async def main():
        factory = FakeFactory()
        pool = Pool(factory, max_size=1, check=healthy)
        a = await pool.acquire()
        waiter = asyncio.create_task(pool.acquire())
        await settle()
        a.broken = True
        pool.release(a)
        with pytest.raises(PoolTimeout):
            await pool.acquire(timeout=0)
        conn = await waiter
        assert conn is not a and conn is factory.opened[1]

    run(main())


def test_cancelled_after_handoff_passes_the_connection_on():
    async def main():
        pool = Pool(FakeFactory(), max_size=1)
        a = await pool.acquire()
        first = asyncio.create_task(pool.acquire())
        await settle()
        second = asyncio.create_task(pool.acquire())
        await settle()
        pool.release(a)        # handed to `first`...
        first.cancel()         # ...which is cancelled before it resumes
        await settle()
        assert first.cancelled()
        assert second.done() and second.result() is a
        assert pool.stats()["waiting"] == 0

    run(main())


def test_cancelled_after_handoff_with_nobody_else_goes_back_to_idle():
    async def main():
        pool = Pool(FakeFactory(), max_size=1)
        a = await pool.acquire()
        first = asyncio.create_task(pool.acquire())
        await settle()
        pool.release(a)
        first.cancel()
        await settle()
        assert pool.stats()["idle"] == 1
        assert await pool.acquire(timeout=0) is a

    run(main())


def test_cancelled_while_waiting():
    async def main():
        pool = Pool(FakeFactory(), max_size=1)
        a = await pool.acquire()
        waiter = asyncio.create_task(pool.acquire())
        await settle()
        waiter.cancel()
        await settle()
        assert pool.stats()["waiting"] == 0
        pool.release(a)
        assert pool.stats()["idle"] == 1

    run(main())


def test_unhealthy_connection_is_replaced_for_the_waiter():
    async def main():
        factory = FakeFactory()
        pool = Pool(factory, max_size=1, check=healthy)
        a = await pool.acquire()
        waiter = asyncio.create_task(pool.acquire())
        await settle()
        a.broken = True
        pool.release(a)
        conn = await waiter
        assert a.closed and conn is not a
        assert factory.calls == 2
        assert pool.stats()["discarded"] == 1
        assert pool.stats()["size"] == 1

    run(main())


def test_closed_connection_is_not_reused():
    async def main():
        factory = FakeFactory()
        pool = Pool(factory, max_size=2)
        a = await pool.acquire()
        a.close()
        pool.release(a)
        assert pool.stats()["discarded"] == 1
        assert await pool.acquire() is not a

    run(main())


def test_factory_failure_frees_the_slot():
    async def main():
        factory = FakeFactory()
        pool = Pool(factory, max_size=1)
        factory.fail_next()
        with pytest.raises(ConnectionError):
            await pool.acquire()
        assert pool.stats()["size"] == 0
        conn = await pool.acquire(timeout=0)
        assert conn is factory.opened[0]

    run(main())


def test_factory_failure_passes_the_slot_to_the_next_waiter():
    async def main():
        factory = FakeFactory()
        pool = Pool(factory, max_size=1, check=healthy)
        a = await pool.acquire()
        first = asyncio.create_task(pool.acquire())
        await settle()
        second = asyncio.create_task(pool.acquire())
        await settle()
        factory.fail_next()
        a.broken = True
        pool.release(a)
        with pytest.raises(ConnectionError):
            await first
        conn = await second
        assert conn is factory.opened[-1] and not conn.closed
        assert pool.stats()["size"] == 1

    run(main())


def test_cancelled_with_a_slot_passes_the_slot_on():
    async def main():
        factory = FakeFactory()
        pool = Pool(factory, max_size=1, check=healthy)
        a = await pool.acquire()
        first = asyncio.create_task(pool.acquire())
        await settle()
        second = asyncio.create_task(pool.acquire())
        await settle()
        a.broken = True
        pool.release(a)        # the slot is handed to `first`
        first.cancel()
        await settle()
        conn = await second
        assert conn is not a
        assert pool.stats()["size"] == 1

    run(main())


def test_close_semantics():
    async def main():
        factory = FakeFactory()
        pool = Pool(factory, max_size=2)
        a = await pool.acquire()
        b = await pool.acquire()
        pool.release(b)
        await pool.close()
        await pool.close()
        assert b.closed and not a.closed
        with pytest.raises(PoolClosed):
            await pool.acquire()
        pool.release(a)
        assert a.closed

    run(main())


def test_connection_that_opens_after_close_is_closed():
    async def main():
        factory = FakeFactory()
        factory.gate = asyncio.Event()
        pool = Pool(factory, max_size=1)
        task = asyncio.create_task(pool.acquire())
        await settle()
        await pool.close()
        factory.gate.set()
        with pytest.raises(PoolClosed):
            await task
        assert factory.opened[0].closed

    run(main())


def test_context_manager_takes_a_timeout_and_always_releases():
    async def main():
        pool = Pool(FakeFactory(), max_size=1)
        with pytest.raises(RuntimeError):
            async with pool.connection(timeout=1) as conn:
                raise RuntimeError("boom")
        assert pool.stats()["idle"] == 1
        async with pool.connection(timeout=0) as again:
            assert again is conn

    run(main())


@pytest.mark.parametrize("seed", range(12))
def test_nothing_is_ever_lost_under_cancellation(seed):
    async def main():
        rng = random.Random(seed)
        factory = FakeFactory()
        pool = Pool(factory, max_size=3, check=healthy)
        done = []

        async def worker(i):
            conn = await pool.acquire()
            try:
                await settle(rng.randint(0, 3))
                if rng.random() < 0.2:
                    conn.broken = True
            finally:
                pool.release(conn)
            done.append(i)

        tasks = [asyncio.create_task(worker(i)) for i in range(40)]
        cancelled = set()
        for _ in range(60):
            await asyncio.sleep(0)
            if rng.random() < 0.3:
                i = rng.randrange(len(tasks))
                if not tasks[i].done():
                    tasks[i].cancel()
                    cancelled.add(i)
            stats = pool.stats()
            assert stats["size"] <= 3
        await asyncio.gather(*tasks, return_exceptions=True)
        for i, task in enumerate(tasks):
            assert task.done()
            if not task.cancelled():
                assert i in done
        stats = pool.stats()
        assert stats["waiting"] == 0 and stats["in_use"] == 0
        assert stats["size"] == stats["idle"] <= 3
        # Every connection still counted is usable and open.
        conns = [await pool.acquire(timeout=0) for _ in range(stats["idle"])]
        assert all(not c.closed for c in conns)

    run(main())
