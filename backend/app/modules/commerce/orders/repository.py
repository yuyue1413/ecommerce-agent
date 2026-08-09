import json
from typing import Any
from uuid import UUID

from app.core.database import get_database_pool
from app.core.errors import DatabaseUnavailableError


async def list_addresses_for_user(user_id: UUID) -> list[dict[str, Any]]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT
                id, receiver_name, phone,
                province_code, province,
                city_code, city,
                district_code, district,
                street_code, street,
                detail, is_default, created_at, updated_at
            FROM user_addresses
            WHERE user_id = $1
            ORDER BY is_default DESC, updated_at DESC
            """,
            user_id,
        )
    return [dict(row) for row in rows]


async def create_address_for_user(*, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    async with pool.acquire() as connection:
        async with connection.transaction():
            is_default = bool(data.get("is_default"))
            if not is_default:
                existing_count = await connection.fetchval(
                    "SELECT COUNT(*) FROM user_addresses WHERE user_id = $1", user_id
                )
                is_default = int(existing_count or 0) == 0
            if is_default:
                await connection.execute("UPDATE user_addresses SET is_default = FALSE WHERE user_id = $1", user_id)
            row = await connection.fetchrow(
                """
                INSERT INTO user_addresses (
                    user_id, receiver_name, phone,
                    province_code, province,
                    city_code, city,
                    district_code, district,
                    street_code, street,
                    detail, is_default
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
                RETURNING
                    id, receiver_name, phone,
                    province_code, province,
                    city_code, city,
                    district_code, district,
                    street_code, street,
                    detail, is_default, created_at, updated_at
                """,
                user_id,
                data["receiver_name"],
                data["phone"],
                data["province_code"],
                data["province"],
                data["city_code"],
                data["city"],
                data["district_code"],
                data["district"],
                data["street_code"],
                data["street"],
                data["detail"],
                is_default,
            )
    return dict(row)


async def update_address_for_user(*, user_id: UUID, address_id: UUID, data: dict[str, Any]) -> dict[str, Any] | None:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    async with pool.acquire() as connection:
        async with connection.transaction():
            if data.get("is_default"):
                await connection.execute("UPDATE user_addresses SET is_default = FALSE WHERE user_id = $1", user_id)
            row = await connection.fetchrow(
                """
                UPDATE user_addresses
                SET receiver_name = $3,
                    phone = $4,
                    province_code = $5,
                    province = $6,
                    city_code = $7,
                    city = $8,
                    district_code = $9,
                    district = $10,
                    street_code = $11,
                    street = $12,
                    detail = $13,
                    is_default = $14,
                    updated_at = NOW()
                WHERE id = $1 AND user_id = $2
                RETURNING
                    id, receiver_name, phone,
                    province_code, province,
                    city_code, city,
                    district_code, district,
                    street_code, street,
                    detail, is_default, created_at, updated_at
                """,
                address_id,
                user_id,
                data["receiver_name"],
                data["phone"],
                data["province_code"],
                data["province"],
                data["city_code"],
                data["city"],
                data["district_code"],
                data["district"],
                data["street_code"],
                data["street"],
                data["detail"],
                bool(data.get("is_default")),
            )
    return dict(row) if row else None


async def delete_address_for_user(*, user_id: UUID, address_id: UUID) -> bool:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    async with pool.acquire() as connection:
        result = await connection.execute(
            "DELETE FROM user_addresses WHERE id = $1 AND user_id = $2", address_id, user_id
        )
    return result == "DELETE 1"


async def create_order_from_cart(*, user_id: UUID, address_id: UUID, clear_cart: bool) -> dict[str, Any]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    async with pool.acquire() as connection:
        async with connection.transaction():
            address = await connection.fetchrow(
                """
                SELECT
                    id, receiver_name, phone,
                    province_code, province,
                    city_code, city,
                    district_code, district,
                    street_code, street,
                    detail, is_default, created_at, updated_at
                FROM user_addresses
                WHERE id = $1 AND user_id = $2
                """,
                address_id,
                user_id,
            )
            if address is None:
                raise ValueError("ADDRESS_NOT_FOUND")
            cart_rows = await connection.fetch(
                """
                SELECT
                    ci.id AS cart_item_id,
                    ci.product_id,
                    ci.quantity,
                    p.name,
                    p.image_url,
                    COALESCE(ps.price, p.price) AS price
                FROM cart_items ci
                JOIN products p ON p.id = ci.product_id
                LEFT JOIN product_skus ps ON ps.id = ci.sku_id
                WHERE ci.user_id = $1
                ORDER BY ci.updated_at DESC
                """,
                user_id,
            )
            if not cart_rows:
                raise ValueError("CART_EMPTY")
            total_quantity = sum(int(row["quantity"]) for row in cart_rows)
            total_amount = sum(float(row["price"]) * int(row["quantity"]) for row in cart_rows)
            address_snapshot = dict(address)
            order = await connection.fetchrow(
                """
                INSERT INTO orders (user_id, address_id, status, total_quantity, total_amount, address_snapshot)
                VALUES ($1, $2, 'pending_payment', $3, $4, $5::jsonb)
                RETURNING id, status, total_quantity, total_amount, address_snapshot, created_at, updated_at
                """,
                user_id,
                address_id,
                total_quantity,
                round(total_amount, 2),
                json.dumps(_jsonable(address_snapshot), ensure_ascii=False, default=str),
            )
            for row in cart_rows:
                quantity = int(row["quantity"])
                unit_price = float(row["price"])
                await connection.execute(
                    """
                    INSERT INTO order_items (order_id, product_id, product_name, image_url, unit_price, quantity, line_amount)
                    VALUES ($1, $2, $3, $4, $5, $6, $7)
                    """,
                    order["id"],
                    row["product_id"],
                    row["name"],
                    row["image_url"],
                    unit_price,
                    quantity,
                    round(unit_price * quantity, 2),
                )
            if clear_cart:
                await connection.execute("DELETE FROM cart_items WHERE user_id = $1", user_id)
    return await fetch_order_for_user(user_id=user_id, order_id=order["id"])


async def list_orders_for_user(user_id: UUID) -> list[dict[str, Any]]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT id, status, total_quantity, total_amount, address_snapshot, created_at, updated_at
            FROM orders
            WHERE user_id = $1
            ORDER BY created_at DESC
            """,
            user_id,
        )
    result = []
    for row in rows:
        order = dict(row)
        order["items"] = await fetch_order_items(order["id"])
        result.append(order)
    return result


async def fetch_order_for_user(*, user_id: UUID, order_id: UUID) -> dict[str, Any] | None:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    async with pool.acquire() as connection:
        row = await connection.fetchrow(
            """
            SELECT id, status, total_quantity, total_amount, address_snapshot, created_at, updated_at
            FROM orders
            WHERE id = $1 AND user_id = $2
            """,
            order_id,
            user_id,
        )
    if row is None:
        return None
    order = dict(row)
    order["items"] = await fetch_order_items(order_id)
    return order


async def fetch_order_items(order_id: UUID) -> list[dict[str, Any]]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT id, product_id, product_name, image_url, unit_price, quantity, line_amount
            FROM order_items
            WHERE order_id = $1
            ORDER BY created_at ASC
            """,
            order_id,
        )
    return [dict(row) for row in rows]


def _jsonable(value: dict[str, Any]) -> dict[str, Any]:
    return {key: str(item) if key in {"id", "created_at", "updated_at"} else item for key, item in value.items()}
