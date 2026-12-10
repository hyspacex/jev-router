import asyncio

from poolkit import Pool
from poolkit.service import AccountService, fan_out
from poolkit.testing import FakeFactory


def test_fan_out_shares_a_small_pool():
    async def main():
        factory = FakeFactory()
        service = AccountService(Pool(factory, max_size=3))
        results = await fan_out(service, list(range(20)))
        assert [r.id for r in results] == list(range(20))
        assert factory.calls == 3
        assert service.timeouts == 0

    asyncio.run(main())
