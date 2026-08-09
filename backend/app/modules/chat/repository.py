from typing import Any
from uuid import UUID
import json

from app.core.database import get_database_pool
from app.core.errors import DatabaseUnavailableError


async def fetch_chat_session_state(*, session_id: UUID) -> dict[str, Any]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        state = await connection.fetchval(
            """
            SELECT current_state
            FROM chat_sessions
            WHERE id = $1
            """,
            session_id,
        )
    if state is None:
        return {}
    if isinstance(state, str):
        return json.loads(state)
    return dict(state)


async def ensure_chat_session(*, session_id: UUID, user_id: UUID, current_state: dict[str, Any]) -> None:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        await connection.execute(
            """
            INSERT INTO chat_sessions (id, user_id, current_state)
            VALUES ($1, $2, $3::jsonb)
            ON CONFLICT (id) DO UPDATE SET
                user_id = EXCLUDED.user_id,
                last_message_at = NOW(),
                updated_at = NOW()
            """,
            session_id,
            user_id,
            json.dumps(current_state, ensure_ascii=False, default=str),
        )


async def update_chat_session_state(*, session_id: UUID, current_state: dict[str, Any]) -> None:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        await connection.execute(
            """
            UPDATE chat_sessions
            SET current_state = $2::jsonb, updated_at = NOW()
            WHERE id = $1
            """,
            session_id,
            json.dumps(current_state, ensure_ascii=False, default=str),
        )


async def insert_chat_message(
    *,
    session_id: UUID,
    role: str,
    content: str,
    structured_data: dict[str, Any] | None = None,
) -> UUID:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        message_id = await connection.fetchval(
            """
            WITH inserted AS (
                INSERT INTO chat_messages (session_id, role, content, structured_data)
                VALUES ($1, $2, $3, $4::jsonb)
                RETURNING id, session_id, content
            ),
            title_update AS (
                UPDATE chat_sessions AS s
                SET
                    title = LEFT(BTRIM(inserted.content), 80),
                    updated_at = NOW()
                FROM inserted
                WHERE s.id = inserted.session_id
                    AND $2 = 'user'
                    AND NULLIF(BTRIM(COALESCE(s.title, '')), '') IS NULL
                    AND NULLIF(BTRIM(inserted.content), '') IS NOT NULL
                RETURNING s.id
            )
            SELECT id
            FROM inserted
            """,
            session_id,
            role,
            content,
            json.dumps(structured_data or {}, ensure_ascii=False, default=str),
        )
    return message_id


async def insert_message_product_refs(
    *,
    message_id: UUID,
    cards: list[dict[str, Any]],
) -> None:
    if not cards:
        return

    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    ref_rows = [
        {
            "product_id": card["product_id"],
            "rank": rank,
            "reason": card.get("reason"),
            "evidence_chunk_ids": card.get("evidence_chunk_ids") or [],
            "card_snapshot": card,
        }
        for rank, card in enumerate(cards, start=1)
    ]
    async with pool.acquire() as connection:
        await connection.execute(
            """
            INSERT INTO message_product_refs (
                message_id, product_id, rank, reason, evidence_chunk_ids, card_snapshot
            )
            SELECT
                $1,
                ref.product_id,
                ref.rank,
                ref.reason,
                ref.evidence_chunk_ids,
                ref.card_snapshot
            FROM jsonb_to_recordset($2::jsonb) AS ref(
                product_id text,
                rank integer,
                reason text,
                evidence_chunk_ids jsonb,
                card_snapshot jsonb
            )
            ON CONFLICT (message_id, rank) DO UPDATE SET
                product_id = EXCLUDED.product_id,
                reason = EXCLUDED.reason,
                evidence_chunk_ids = EXCLUDED.evidence_chunk_ids,
                card_snapshot = EXCLUDED.card_snapshot
            """,
            message_id,
            json.dumps(ref_rows, ensure_ascii=False, default=str),
        )


async def list_chat_sessions_for_user(*, user_id: UUID) -> list[dict[str, Any]]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT
                s.id,
                COALESCE(NULLIF(BTRIM(s.title), ''), '新对话') AS title,
                s.last_message_at,
                s.created_at,
                s.updated_at
            FROM chat_sessions s
            WHERE s.user_id = $1
            ORDER BY COALESCE(s.last_message_at, s.updated_at, s.created_at) DESC
            """,
            user_id,
        )
    return [dict(row) for row in rows]


async def fetch_chat_session_for_user(*, session_id: UUID, user_id: UUID) -> dict[str, Any] | None:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        row = await connection.fetchrow(
            """
            SELECT
                s.id,
                COALESCE(NULLIF(BTRIM(s.title), ''), '新对话') AS title,
                s.last_message_at,
                s.created_at,
                s.updated_at
            FROM chat_sessions s
            WHERE s.id = $1 AND s.user_id = $2
            """,
            session_id,
            user_id,
        )
    return dict(row) if row else None


async def fetch_chat_messages_for_session(*, session_id: UUID) -> list[dict[str, Any]]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT
                m.id,
                m.role,
                m.content,
                m.structured_data,
                m.created_at,
                COALESCE(
                    jsonb_agg(mpr.card_snapshot ORDER BY mpr.rank)
                        FILTER (WHERE mpr.card_snapshot IS NOT NULL),
                    '[]'::jsonb
                ) AS product_cards
            FROM chat_messages m
            LEFT JOIN message_product_refs mpr ON mpr.message_id = m.id
            WHERE m.session_id = $1
            GROUP BY m.id, m.role, m.content, m.structured_data, m.created_at
            ORDER BY m.created_at ASC, m.id ASC
            """,
            session_id,
        )
    return [dict(row) for row in rows]


async def delete_chat_session_for_user(*, session_id: UUID, user_id: UUID) -> bool:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        async with connection.transaction():
            exists = await connection.fetchval(
                "SELECT EXISTS(SELECT 1 FROM chat_sessions WHERE id = $1 AND user_id = $2)",
                session_id,
                user_id,
            )
            if not exists:
                return False
            message_ids = await connection.fetch(
                "SELECT id FROM chat_messages WHERE session_id = $1",
                session_id,
            )
            ids = [row["id"] for row in message_ids]
            if ids:
                await connection.execute("DELETE FROM message_product_refs WHERE message_id = ANY($1::uuid[])", ids)
                await connection.execute("DELETE FROM chat_message_media WHERE message_id = ANY($1::uuid[])", ids)
            await connection.execute("DELETE FROM chat_messages WHERE session_id = $1", session_id)
            await connection.execute("DELETE FROM chat_sessions WHERE id = $1 AND user_id = $2", session_id, user_id)
    return True
