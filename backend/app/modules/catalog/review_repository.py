from typing import Any
from uuid import UUID

from app.core.config import get_settings
from app.core.database import get_database_pool
from app.core.errors import DatabaseUnavailableError
from app.core.runtime_cache import TTLCache, fingerprint_payload


_public_rating_summary_cache = TTLCache(max_size=512, default_ttl_seconds=60)


async def fetch_product_rating_summaries(
    *, product_ids: list[str], user_id: UUID | None = None
) -> dict[str, dict[str, Any]]:
    if not product_ids:
        return {}
    cache_key = _public_rating_summary_cache_key(product_ids=product_ids, user_id=user_id)
    if cache_key is not None:
        cached = _public_rating_summary_cache.get(cache_key)
        if cached is not None:
            return cached

    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT
                product_id,
                ROUND(AVG(rating)::numeric, 2) AS average_rating,
                COUNT(*)::int AS review_count
            FROM product_reviews
            WHERE product_id = ANY($1::text[])
            GROUP BY product_id
            """,
            product_ids,
        )
        mine_rows = []
        if user_id is not None:
            mine_rows = await connection.fetch(
                """
                SELECT product_id, rating
                FROM product_reviews
                WHERE user_id = $1 AND product_id = ANY($2::text[])
                """,
                user_id,
                product_ids,
            )

    result = {
        str(row["product_id"]): {
            "product_id": str(row["product_id"]),
            "average_rating": float(row["average_rating"]) if row["average_rating"] is not None else None,
            "review_count": int(row["review_count"] or 0),
            "my_rating": None,
        }
        for row in rows
    }
    for product_id in product_ids:
        result.setdefault(
            product_id, {"product_id": product_id, "average_rating": None, "review_count": 0, "my_rating": None}
        )
    for row in mine_rows:
        result[str(row["product_id"])]["my_rating"] = int(row["rating"])
    if cache_key is not None:
        _public_rating_summary_cache.set(cache_key, result)
    return result


async def list_product_reviews(*, product_id: str) -> list[dict[str, Any]]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT id, user_id, product_id, nickname, rating, content, created_at, updated_at
            FROM product_reviews
            WHERE product_id = $1
            ORDER BY updated_at DESC, id DESC
            """,
            product_id,
        )
    return [dict(row) for row in rows]


async def upsert_product_review(
    *,
    user_id: UUID,
    nickname: str,
    product_id: str,
    rating: int,
    content: str | None,
) -> dict[str, Any]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        product_exists = await connection.fetchval("SELECT EXISTS(SELECT 1 FROM products WHERE id = $1)", product_id)
        if not product_exists:
            raise ValueError("PRODUCT_NOT_FOUND")
        row = await connection.fetchrow(
            """
            INSERT INTO product_reviews (user_id, product_id, nickname, rating, content)
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (user_id, product_id) WHERE user_id IS NOT NULL DO UPDATE SET
                nickname = EXCLUDED.nickname,
                rating = EXCLUDED.rating,
                content = EXCLUDED.content,
                updated_at = NOW()
            RETURNING id, user_id, product_id, nickname, rating, content, created_at, updated_at
            """,
            user_id,
            product_id,
            nickname,
            rating,
            content,
        )
    clear_public_rating_summary_cache()
    return dict(row)


def clear_public_rating_summary_cache() -> None:
    _public_rating_summary_cache.clear()


def _public_rating_summary_cache_key(*, product_ids: list[str], user_id: UUID | None) -> str | None:
    if user_id is not None:
        return None
    settings = get_settings()
    if not getattr(settings, "db_public_cache_enabled", True):
        return None
    _public_rating_summary_cache.max_size = int(getattr(settings, "db_public_cache_max_size", 512))
    _public_rating_summary_cache.default_ttl_seconds = float(getattr(settings, "db_public_cache_ttl_seconds", 60))
    return fingerprint_payload(
        {"kind": "public_rating_summary", "product_ids": sorted({str(item) for item in product_ids})},
        version="db-public-cache-v1",
    )
