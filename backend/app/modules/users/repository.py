from typing import Any
from uuid import UUID

from app.core.database import get_database_pool
from app.core.errors import DatabaseUnavailableError


async def create_user(*, account: str, password_hash: str, nickname: str | None) -> dict[str, Any]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        row = await connection.fetchrow(
            """
            INSERT INTO users (account, password_hash, nickname)
            VALUES ($1, $2, $3)
            RETURNING id, account, nickname
            """,
            account,
            password_hash,
            nickname,
        )
    return dict(row)


async def fetch_user_by_account(account: str) -> dict[str, Any] | None:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        row = await connection.fetchrow(
            """
            SELECT id, account, password_hash, nickname
            FROM users
            WHERE account = $1
            """,
            account,
        )
    return dict(row) if row else None


async def fetch_user_by_id(user_id: UUID) -> dict[str, Any] | None:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        row = await connection.fetchrow(
            """
            SELECT id, account, nickname
            FROM users
            WHERE id = $1
            """,
            user_id,
        )
    return dict(row) if row else None


async def update_user_nickname(*, user_id: UUID, nickname: str | None) -> dict[str, Any] | None:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        row = await connection.fetchrow(
            """
            UPDATE users
            SET nickname = $2, updated_at = NOW()
            WHERE id = $1
            RETURNING id, account, nickname
            """,
            user_id,
            nickname,
        )
    return dict(row) if row else None


async def touch_last_login(user_id: UUID) -> None:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        await connection.execute(
            """
            UPDATE users
            SET last_login_at = NOW(), updated_at = NOW()
            WHERE id = $1
            """,
            user_id,
        )
