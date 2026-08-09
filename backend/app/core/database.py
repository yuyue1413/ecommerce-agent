import logging
import asyncio
from time import monotonic

import asyncpg

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()
_pool: asyncpg.Pool | None = None
_last_connect_failure_at: float | None = None


async def connect_database() -> None:
    global _pool, _last_connect_failure_at
    if _pool is not None:
        return
    if _is_in_connect_backoff():
        return

    try:
        timeout = float(settings.postgres_connect_timeout_seconds)
        _pool = await asyncio.wait_for(
            asyncpg.create_pool(
                dsn=settings.database_url,
                min_size=settings.postgres_min_pool_size,
                max_size=settings.postgres_max_pool_size,
                timeout=timeout,
                command_timeout=timeout,
            ),
            timeout=timeout,
        )
        _last_connect_failure_at = None
        logger.info("PostgreSQL pool initialized")
    except Exception as exc:
        _pool = None
        _last_connect_failure_at = monotonic()
        logger.warning("PostgreSQL pool initialization failed: %s", exc)


async def close_database() -> None:
    global _pool, _last_connect_failure_at
    if _pool is not None:
        await _pool.close()
        _pool = None
        _last_connect_failure_at = None
        logger.info("PostgreSQL pool closed")


async def get_database_pool() -> asyncpg.Pool | None:
    if _pool is None:
        await connect_database()
    return _pool


async def check_database() -> bool:
    global _pool
    if _pool is None:
        await connect_database()

    if _pool is None:
        return False

    try:
        async with _pool.acquire() as connection:
            await connection.fetchval("SELECT 1")
        return True
    except Exception as exc:
        logger.warning("PostgreSQL health check failed: %s", exc)
        return False


def _is_in_connect_backoff() -> bool:
    if _last_connect_failure_at is None:
        return False
    backoff = float(settings.postgres_reconnect_backoff_seconds)
    return backoff > 0 and monotonic() - _last_connect_failure_at < backoff
