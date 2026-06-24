"""Postgres connection pool for the BFF."""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator, Optional

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

DATABASE_URL = os.environ.get("DATABASE_URL", "")

# When PHTNAI_HEALTH_CHECK_MODE=1 the BFF starts without a live database so
# that the /healthz probe can succeed during local docker build-checks.
# All endpoints that touch the DB will still fail — that is intentional.
# Normal production runs leave this unset (or "0") and get an eagerly-
# validated connection pool at startup.
_HEALTH_CHECK_MODE = os.environ.get("PHTNAI_HEALTH_CHECK_MODE", "0") == "1"

_pool: Optional[ConnectionPool] = None


def _get_pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        _pool = ConnectionPool(
            DATABASE_URL, min_size=1, max_size=8, kwargs={"row_factory": dict_row}
        )
    return _pool


if not _HEALTH_CHECK_MODE:
    # Eagerly create the pool so connection errors surface at startup in
    # normal (non-health-check) operation.  Wrapped in try/except so a
    # slow or unreachable DB does not hang the uvicorn worker indefinitely
    # (which would cause nginx to return 504 on every request).
    try:
        pool: ConnectionPool = _get_pool()
    except Exception as _pool_err:  # pragma: no cover
        import logging as _logging
        _logging.getLogger(__name__).error(
            "DB pool creation failed at startup (will retry on first request): %s", _pool_err
        )
        pool = None  # type: ignore[assignment]
else:
    pool = None  # type: ignore[assignment]


@contextmanager
def conn() -> Iterator[psycopg.Connection]:
    with _get_pool().connection() as c:
        yield c
