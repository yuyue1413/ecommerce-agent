from typing import Any

from langgraph.checkpoint.memory import MemorySaver

from app.core.config import get_settings
from app.core.database import get_database_pool


_postgres_pool: Any | None = None


async def build_langgraph_checkpointer() -> Any:
    settings = get_settings()
    if not settings.langgraph_checkpoint_enabled:
        return MemorySaver()
    if settings.langgraph_checkpoint_backend.lower() != "postgres":
        return MemorySaver()

    try:
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
        from psycopg_pool import AsyncConnectionPool
    except Exception as exc:  # pragma: no cover - depends on optional runtime import.
        raise RuntimeError(
            "Postgres checkpoint backend requires langgraph-checkpoint-postgres and psycopg_pool"
        ) from exc

    global _postgres_pool
    if _postgres_pool is None:
        _postgres_pool = AsyncConnectionPool(
            conninfo=settings.database_url,
            min_size=settings.postgres_min_pool_size,
            max_size=settings.postgres_max_pool_size,
            open=False,
            kwargs={"autocommit": True, "prepare_threshold": 0},
        )
        await _postgres_pool.open()
    return AsyncPostgresSaver(_postgres_pool)


async def delete_checkpoints_for_thread(thread_id: str) -> None:
    pool = await get_database_pool()
    if pool is None:
        return
    async with pool.acquire() as connection:
        for table in ("checkpoint_writes", "checkpoint_blobs", "checkpoints"):
            try:
                await connection.execute(f"DELETE FROM {table} WHERE thread_id = $1", thread_id)
            except Exception:
                continue
