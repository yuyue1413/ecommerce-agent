from typing import Any
from uuid import UUID

from app.modules.memory import repository


async def list_user_preferences(*, user_id: UUID | str) -> list[dict[str, Any]]:
    return await repository.list_user_preferences(user_id=user_id)


async def upsert_user_preference(
    *,
    user_id: UUID | str,
    key: str,
    value: dict[str, Any],
    confidence: float = 1.0,
    source: str | None = "user",
) -> dict[str, Any]:
    return await repository.upsert_user_preference(
        user_id=user_id,
        key=key,
        value=value,
        confidence=confidence,
        source=source,
    )


async def delete_user_preference(*, user_id: UUID | str, key: str) -> bool:
    return await repository.delete_user_preference(user_id=user_id, key=key)


async def delete_agent_memories_for_session(*, user_id: UUID | str, session_id: UUID | str) -> int:
    return await repository.delete_agent_memories_for_session(user_id=user_id, session_id=session_id)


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
    return await repository.insert_agent_memory(
        user_id=user_id,
        session_id=session_id,
        memory_type=memory_type,
        content=content,
        structured_data=structured_data,
        embedding=embedding,
        importance=importance,
    )


async def list_recent_agent_memories(*, user_id: UUID | str, limit: int = 5) -> list[dict[str, Any]]:
    return await repository.list_recent_agent_memories(user_id=user_id, limit=limit)
