"""The account service's use of the pool: a realistic caller.

Handlers run inside request tasks that the web framework cancels when the
client disconnects, so cancellation in the middle of `acquire` is routine.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from poolkit.errors import PoolTimeout
from poolkit.pool import Pool

ACQUIRE_TIMEOUT = 2.0


@dataclass
class Account:
    id: int
    balance_cents: int


class AccountService:
    def __init__(self, pool: Pool) -> None:
        self._pool = pool
        self.timeouts = 0

    async def balance(self, account_id: int) -> Account | None:
        try:
            async with self._pool.connection(timeout=ACQUIRE_TIMEOUT) as conn:
                await conn.execute(f"select balance from accounts where id = {int(account_id)}")
                return Account(account_id, 0)
        except PoolTimeout:
            self.timeouts += 1
            return None

    async def transfer(self, source: int, target: int, cents: int) -> None:
        if cents <= 0:
            raise ValueError("transfer must be positive")
        async with self._pool.connection(timeout=ACQUIRE_TIMEOUT) as conn:
            await conn.execute("begin")
            await conn.execute(f"update accounts set balance = balance - {cents} where id = {source}")
            await conn.execute(f"update accounts set balance = balance + {cents} where id = {target}")
            await conn.execute("commit")

    async def health(self) -> dict:
        stats = self._pool.stats()
        stats["healthy"] = stats["waiting"] == 0 or stats["size"] == self._pool.max_size
        return stats


async def fan_out(service: AccountService, ids: list[int]) -> list[Account | None]:
    return await asyncio.gather(*(service.balance(i) for i in ids))
