import re
import json
from typing import Any
from uuid import UUID
import logging

from fastapi import HTTPException

from app.agent.graph.checkpoint import delete_checkpoints_for_thread
from app.modules.chat.repository import (
    delete_chat_session_for_user,
    fetch_chat_messages_for_session,
    fetch_chat_session_for_user,
    list_chat_sessions_for_user,
)
from app.modules.memory.service import delete_agent_memories_for_session
from app.modules.chat.history_schemas import (
    ChatHistoryItem,
    ChatHistoryProductCard,
    ChatHistorySessionDetail,
    ChatHistorySessionListResponse,
    ChatHistorySessionSummary,
)

logger = logging.getLogger(__name__)

_PRODUCT_CARD_PLACEHOLDER_RE = re.compile(
    r"\[\[\s*(?:PRODUCT_CARD|product_card|product|card)\s*[:=][^\]]+\]\]",
    re.IGNORECASE,
)


async def list_user_chat_sessions(user_id: str) -> ChatHistorySessionListResponse:
    rows = await list_chat_sessions_for_user(user_id=UUID(user_id))
    return ChatHistorySessionListResponse(sessions=[_summary_from_row(row) for row in rows])


async def get_user_chat_session(*, user_id: str, session_id: str) -> ChatHistorySessionDetail:
    user_uuid = UUID(user_id)
    session_uuid = UUID(session_id)
    session = await fetch_chat_session_for_user(session_id=session_uuid, user_id=user_uuid)
    if session is None:
        raise HTTPException(
            status_code=404, detail={"code": "CHAT_SESSION_NOT_FOUND", "message": "Chat session not found"}
        )
    messages = await fetch_chat_messages_for_session(session_id=session_uuid)
    return build_chat_history_detail(session=session, messages=messages)


async def delete_user_chat_session(*, user_id: str, session_id: str) -> None:
    deleted = await delete_chat_session_for_user(session_id=UUID(session_id), user_id=UUID(user_id))
    if not deleted:
        raise HTTPException(
            status_code=404, detail={"code": "CHAT_SESSION_NOT_FOUND", "message": "Chat session not found"}
        )
    try:
        await delete_agent_memories_for_session(user_id=UUID(user_id), session_id=UUID(session_id))
        await delete_checkpoints_for_thread(session_id)
    except Exception as exc:
        logger.warning("Failed to cleanup session side data: session_id=%s error=%s", session_id, exc)


def build_chat_history_detail(*, session: dict[str, Any], messages: list[dict[str, Any]]) -> ChatHistorySessionDetail:
    items = build_chat_history_items(messages)
    title = str(session.get("title") or "").strip()
    if not title:
        title = next(
            (item.content for item in items if item.type == "message" and item.role == "user" and item.content),
            "新对话",
        )
    return ChatHistorySessionDetail(
        session_id=str(session["id"]),
        title=title[:48],
        created_at=session["created_at"],
        updated_at=session.get("updated_at") or session["created_at"],
        last_message_at=session.get("last_message_at"),
        items=items,
    )


def build_chat_history_items(messages: list[dict[str, Any]]) -> list[ChatHistoryItem]:
    items: list[ChatHistoryItem] = []
    for message in messages:
        structured = _as_dict(message.get("structured_data"))
        trace_id = structured.get("trace_id")
        message_id = str(message["id"])
        role = str(message.get("role") or "")
        content = _strip_product_card_placeholders(str(message.get("content") or ""))
        if content:
            items.append(
                ChatHistoryItem(
                    id=message_id,
                    type="message",
                    role=role,
                    content=str(content),
                    trace_id=trace_id,
                    created_at=message.get("created_at"),
                )
            )
        product_cards = _as_list(structured.get("product_cards")) or _as_list(message.get("product_cards"))
        cards = [_card_from_dict(card) for card in product_cards if isinstance(card, dict)]
        cards = [card for card in cards if card.product_id]
        if cards:
            items.append(
                ChatHistoryItem(
                    id=f"{message_id}-cards",
                    type="product_cards",
                    cards=cards,
                    trace_id=trace_id,
                    created_at=message.get("created_at"),
                )
            )
        clarification = structured.get("clarification")
        if isinstance(clarification, dict):
            items.append(
                ChatHistoryItem(
                    id=f"{message_id}-clarification",
                    type="clarification",
                    question=str(clarification.get("question") or ""),
                    options=[str(item) for item in clarification.get("options") or []],
                    trace_id=trace_id,
                    created_at=message.get("created_at"),
                )
            )
        compare_table = structured.get("compare_table")
        if isinstance(compare_table, dict):
            items.append(
                ChatHistoryItem(
                    id=f"{message_id}-compare",
                    type="compare_table",
                    columns=[str(item) for item in compare_table.get("columns") or []],
                    rows=[[str(cell) for cell in row] for row in compare_table.get("rows") or []],
                    conclusion=str(compare_table.get("conclusion") or ""),
                    trace_id=trace_id,
                    created_at=message.get("created_at"),
                )
            )
    return items


def _summary_from_row(row: dict[str, Any]) -> ChatHistorySessionSummary:
    return ChatHistorySessionSummary(
        session_id=str(row["id"]),
        title=str(row.get("title") or "新对话")[:48],
        created_at=row["created_at"],
        updated_at=row.get("updated_at") or row["created_at"],
        last_message_at=row.get("last_message_at"),
    )


def _card_from_dict(value: dict[str, Any]) -> ChatHistoryProductCard:
    return ChatHistoryProductCard(
        product_id=str(value.get("product_id") or ""),
        name=str(value.get("name") or "商品"),
        price=float(value.get("price") or 0),
        image_url=value.get("image_url"),
        reason=str(value.get("reason") or ""),
        average_rating=value.get("average_rating"),
        review_count=int(value.get("review_count") or 0),
        my_rating=value.get("my_rating"),
        highlights=[str(item) for item in value.get("highlights") or []],
        risks=[str(item) for item in value.get("risks") or []],
        best_sku=value.get("best_sku") if isinstance(value.get("best_sku"), dict) else None,
        price_range=value.get("price_range") if isinstance(value.get("price_range"), dict) else None,
        review_summary=value.get("review_summary"),
    )


def _strip_product_card_placeholders(value: str) -> str:
    return _PRODUCT_CARD_PLACEHOLDER_RE.sub("", value).strip()


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.strip():
        parsed = _parse_json(value)
        if isinstance(parsed, dict):
            return parsed
    return {}


def _as_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str) and value.strip():
        parsed = _parse_json(value)
        if isinstance(parsed, list):
            return parsed
    return []


def _parse_json(value: str) -> Any:
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return None
