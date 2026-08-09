from typing import Any
from uuid import UUID
import json

from app.core.database import get_database_pool
from app.core.errors import DatabaseUnavailableError


async def list_user_preferences(*, user_id: UUID | str) -> list[dict[str, Any]]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT id, user_id, key, value, confidence, source, created_at, updated_at
            FROM user_preferences
            WHERE user_id = $1::uuid
            ORDER BY updated_at DESC, key ASC
            """,
            str(user_id),
        )
    return [_normalize_jsonb(dict(row), "value") for row in rows]


async def upsert_user_preference(
    *,
    user_id: UUID | str,
    key: str,
    value: dict[str, Any],
    confidence: float = 1.0,
    source: str | None = "user",
) -> dict[str, Any]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    async with pool.acquire() as connection:
        row = await connection.fetchrow(
            """
            INSERT INTO user_preferences (user_id, key, value, confidence, source)
            VALUES ($1::uuid, $2, $3::jsonb, $4, $5)
            ON CONFLICT (user_id, key) DO UPDATE SET
                value = EXCLUDED.value,
                confidence = GREATEST(user_preferences.confidence, EXCLUDED.confidence),
                source = COALESCE(EXCLUDED.source, user_preferences.source),
                updated_at = NOW()
            RETURNING id, user_id, key, value, confidence, source, created_at, updated_at
            """,
            str(user_id),
            key,
            json.dumps(value, ensure_ascii=False, default=str),
            confidence,
            source,
        )
    return _normalize_jsonb(dict(row), "value")


async def delete_user_preference(*, user_id: UUID | str, key: str) -> bool:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    async with pool.acquire() as connection:
        result = await connection.execute(
            """
            DELETE FROM user_preferences
            WHERE user_id = $1::uuid AND key = $2
            """,
            str(user_id),
            key,
        )
    return result.endswith("1")


async def delete_agent_memories_for_session(*, user_id: UUID | str, session_id: UUID | str) -> int:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    async with pool.acquire() as connection:
        result = await connection.execute(
            """
            DELETE FROM agent_memories
            WHERE user_id = $1::uuid AND session_id = $2::uuid
            """,
            str(user_id),
            str(session_id),
        )
    return _affected_count(result)


async def insert_agent_memory(
    *,
    user_id: UUID | str,
    session_id: UUID | str | None,
    memory_type: str,
    content: str,
    structured_data: dict[str, Any] | None = None,
    embedding: list[float] | None = None,
    importance: float = 0.5,
) -> dict[str, Any]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    vector_literal = None if embedding is None else "[" + ",".join(str(float(value)) for value in embedding) + "]"
    async with pool.acquire() as connection:
        row = await connection.fetchrow(
            """
            INSERT INTO agent_memories (
                user_id, session_id, memory_type, content, structured_data, embedding, importance
            )
            VALUES ($1::uuid, $2::uuid, $3, $4, $5::jsonb, $6::halfvec, $7)
            RETURNING id, user_id, session_id, memory_type, content, structured_data, importance, created_at
            """,
            str(user_id),
            str(session_id) if session_id else None,
            memory_type,
            content,
            json.dumps(structured_data or {}, ensure_ascii=False, default=str),
            vector_literal,
            importance,
        )
    return _normalize_jsonb(dict(row), "structured_data")


async def list_recent_agent_memories(*, user_id: UUID | str, limit: int = 5) -> list[dict[str, Any]]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT id, user_id, session_id, memory_type, content, structured_data, importance, created_at
            FROM agent_memories
            WHERE user_id = $1::uuid
            ORDER BY created_at DESC
            LIMIT $2
            """,
            str(user_id),
            limit,
        )
    return [_normalize_jsonb(dict(row), "structured_data") for row in rows]


def _normalize_jsonb(row: dict[str, Any], key: str) -> dict[str, Any]:
    value = row.get(key)
    if isinstance(value, str):
        row[key] = json.loads(value)
    elif value is None:
        row[key] = {}
    return row


def _affected_count(status: str) -> int:
    try:
        return int(status.split()[-1])
    except Exception:
        return 0
