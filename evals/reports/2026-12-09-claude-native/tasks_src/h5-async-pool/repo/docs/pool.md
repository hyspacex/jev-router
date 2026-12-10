# Pool behaviour

`Pool(factory, *, max_size, check=None)`

- `factory` is an `async` callable returning a new connection.
- `max_size` (>= 1) is the most connections that may exist at once, counting
  connections that are idle, in use, **or still being opened**.
- `check(conn) -> bool`, if given, is called on every `release`; `False`
  means the connection must not be reused. A connection whose `closed`
  attribute is true is never reused either.

Connections only need a `close()` method (synchronous) and, optionally, a
`closed` attribute.

## Acquiring

`await pool.acquire(timeout=None)` returns a connection for the caller's
exclusive use. `async with pool.connection(timeout=None) as conn:` acquires and
always releases.

1. If nobody is waiting and a connection is idle, the most recently released
   idle connection is returned (LIFO keeps the hot connections hot).
2. Otherwise, if nobody is waiting and fewer than `max_size` connections
   exist, a slot is reserved and `factory()` is awaited to open a new one.
3. Otherwise the caller waits in a queue. Waiters are served strictly in
   arrival order (FIFO).
4. **No barging.** A caller never takes an idle connection or a free slot
   while other callers are already waiting, even if the waiters have not been
   scheduled yet. Whatever becomes available goes to the head of the queue.
5. `timeout` is the longest the caller will wait **in the queue**, in
   seconds. `None` waits forever. `0` means do not wait at all: if rules 1
   and 2 cannot serve the caller immediately, fail at once. When the time runs
   out, `acquire` raises `PoolTimeout` (a subclass of the built-in
   `TimeoutError`). Opening a connection with `factory()` is not covered by
   the timeout.
6. If a waiting caller is cancelled or times out, it leaves the queue. If a
   connection (or a slot) had already been handed to it but it had not yet
   resumed, that connection or slot is passed on exactly as if it had just
   been released: to the next waiter, or back to idle. **Nothing is ever
   lost**, so the pool can never end up with waiters and an unused connection
   or free slot at the same time.

## Releasing

`pool.release(conn)` is synchronous.

7. Releasing a connection that is not currently checked out from this pool
   (never acquired, or released twice) raises `ValueError`.
8. If the connection fails `check`, or is `closed`, it is discarded: `close()`
   is called, it stops counting towards `max_size`, and the freed slot is
   handed to the head of the queue, whose `acquire` then opens a new
   connection with `factory()`.
9. Otherwise, if someone is waiting, the connection is handed directly to the
   head of the queue. Otherwise it goes back to idle.

## Opening fails

10. If `factory()` raises, the slot that was reserved for it is freed and the
    exception propagates out of that caller's `acquire`. The freed slot goes
    to the head of the queue like any other freed slot.

## Closing

11. `await pool.close()` is idempotent. It closes all idle connections and
    makes every waiting `acquire` raise `PoolClosed`. Connections in use are
    closed when they are released. Any `acquire` after `close` raises
    `PoolClosed`. A connection that finishes opening after `close` is closed
    and its `acquire` raises `PoolClosed`.

## Introspection

12. `pool.stats()` returns a dict with these integer keys:
    `size` (connections that exist or are being opened), `idle`, `in_use`,
    `waiting` (callers in the queue), `created` (successful `factory()`
    calls so far) and `discarded` (connections dropped by rule 8).
