# poolkit

A small asyncio connection pool used by the account service to talk to the
ledger database. It knows nothing about databases: it calls an async
`factory()` to open a connection and an optional `check(conn)` to decide
whether a returned connection can be reused.

```python
pool = Pool(open_connection, max_size=10, check=lambda c: not c.broken)
async with pool.connection() as conn:
    await conn.execute("select 1")
```

The behaviour is specified in [docs/pool.md](docs/pool.md). `poolkit/service.py`
is the account service's use of it, kept here as a realistic caller.

Run the tests with `python -m pytest -q tests/`.
