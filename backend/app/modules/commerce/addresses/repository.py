from typing import Any

from app.core.database import get_database_pool
from app.core.errors import DatabaseUnavailableError


async def list_address_regions(*, parent_code: str | None) -> list[dict[str, Any]]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT code, parent_code, level, name, sort_order, is_active, created_at, updated_at
            FROM address_regions
            WHERE is_active = TRUE
              AND (($1::text IS NULL AND parent_code IS NULL) OR parent_code = $1)
            ORDER BY sort_order ASC, code ASC
            """,
            parent_code,
        )
    return [dict(row) for row in rows]


async def fetch_address_regions_by_codes(codes: list[str]) -> dict[str, dict[str, Any]]:
    if not codes:
        return {}
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT code, parent_code, level, name, sort_order, is_active, created_at, updated_at
            FROM address_regions
            WHERE code = ANY($1::text[])
            """,
            codes,
        )
    return {row["code"]: dict(row) for row in rows}
