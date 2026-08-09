from typing import Any
from uuid import UUID

from app.core.database import get_database_pool
from app.core.errors import DatabaseUnavailableError


async def upsert_cart_item(*, user_id: UUID, product_id: str, sku_id: str | None, quantity: int) -> dict[str, Any]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        product_exists = await connection.fetchval("SELECT EXISTS (SELECT 1 FROM products WHERE id = $1)", product_id)
        if not product_exists:
            raise ValueError("PRODUCT_NOT_FOUND")
        if sku_id is not None:
            sku_exists = await connection.fetchval(
                "SELECT EXISTS (SELECT 1 FROM product_skus WHERE id = $1 AND product_id = $2)",
                sku_id,
                product_id,
            )
            if not sku_exists:
                raise ValueError("SKU_NOT_FOUND")

        existing = await connection.fetchrow(
            """
            SELECT id
            FROM cart_items
            WHERE user_id = $1 AND product_id = $2 AND sku_id IS NOT DISTINCT FROM $3
            """,
            user_id,
            product_id,
            sku_id,
        )
        if existing:
            row = await connection.fetchrow(
                """
                UPDATE cart_items
                SET quantity = quantity + $2, updated_at = NOW()
                WHERE id = $1
                RETURNING id, product_id, sku_id, quantity
                """,
                existing["id"],
                quantity,
            )
        else:
            row = await connection.fetchrow(
                """
                INSERT INTO cart_items (user_id, product_id, sku_id, quantity)
                VALUES ($1, $2, $3, $4)
                RETURNING id, product_id, sku_id, quantity
                """,
                user_id,
                product_id,
                sku_id,
                quantity,
            )
    return dict(row)


async def fetch_cart_items(user_id: UUID) -> list[dict[str, Any]]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT
                ci.id,
                ci.product_id,
                ci.sku_id,
                ci.quantity,
                p.name,
                COALESCE(ps.price, p.price) AS price,
                p.image_url
            FROM cart_items ci
            JOIN products p ON p.id = ci.product_id
            LEFT JOIN product_skus ps ON ps.id = ci.sku_id
            WHERE ci.user_id = $1
            ORDER BY ci.updated_at DESC
            """,
            user_id,
        )
    return [dict(row) for row in rows]


async def delete_cart_item_by_id(*, user_id: UUID, item_id: UUID) -> bool:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        result = await connection.execute(
            """
            DELETE FROM cart_items
            WHERE id = $1 AND user_id = $2
            """,
            item_id,
            user_id,
        )
    return result == "DELETE 1"


async def update_cart_item_quantity(*, user_id: UUID, item_id: UUID, quantity: int) -> bool:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        row = await connection.fetchrow(
            """
            UPDATE cart_items
            SET quantity = $3, updated_at = NOW()
            WHERE id = $1 AND user_id = $2
            RETURNING id
            """,
            item_id,
            user_id,
            quantity,
        )
    return row is not None
