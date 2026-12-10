"""Errors raised by the pool."""


class PoolError(Exception):
    """Base class for pool errors."""


class PoolClosed(PoolError):
    """The pool has been closed."""


class PoolTimeout(PoolError, TimeoutError):
    """`acquire` waited longer than its timeout."""
