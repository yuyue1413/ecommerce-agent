from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, StreamingResponse

from app.modules.users.schemas import UserPublic
from app.modules.chat.schemas import ChatAttachment, ChatStreamRequest
from app.modules.chat.history_schemas import ChatHistorySessionDetail, ChatHistorySessionListResponse
from app.modules.users.auth_service import get_current_user
from app.modules.chat.attachment_service import attachment_file_response, save_chat_attachment
from app.modules.chat.url_service import (
    attachment_response_base_url_from_request,
    normalize_external_image_url,
    public_base_url_from_request,
)
from app.modules.chat.history_service import delete_user_chat_session, get_user_chat_session, list_user_chat_sessions
from app.agent.services.chat_stream_service import stream_chat_events

router = APIRouter()


@router.post("/stream")
async def chat_stream_api(payload: ChatStreamRequest, request: Request) -> StreamingResponse:
    public_base_url = _optional_public_base_url(request)
    payload = _normalize_attachment_urls(payload, public_base_url=public_base_url)
    return StreamingResponse(
        stream_chat_events(request=payload, base_url=str(request.base_url).rstrip("/")),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _optional_public_base_url(request: Request) -> str | None:
    try:
        return public_base_url_from_request(request)
    except HTTPException:
        return None


def _normalize_attachment_urls(payload: ChatStreamRequest, *, public_base_url: str | None) -> ChatStreamRequest:
    attachments = []
    changed = False
    for attachment in payload.attachments:
        if attachment.type == "image":
            normalized = normalize_external_image_url(attachment.url, public_base_url=public_base_url)
            if normalized and normalized != attachment.url:
                attachments.append(attachment.model_copy(update={"url": normalized}))
                changed = True
                continue
        attachments.append(attachment)
    return payload.model_copy(update={"attachments": attachments}) if changed else payload


@router.post("/attachments", response_model=ChatAttachment)
async def upload_chat_attachment_api(
    request: Request,
    filename: str | None = Query(default=None, max_length=255),
    user_id: str | None = Query(default=None, max_length=128),
    content_type: str | None = Header(default=None, alias="Content-Type"),
) -> ChatAttachment:
    return await save_chat_attachment(
        base_url=attachment_response_base_url_from_request(request),
        content=await request.body(),
        filename=filename,
        mime_type=content_type,
        user_id=user_id,
    )


@router.get("/attachments/{attachment_id}")
async def get_chat_attachment_api(
    attachment_id: str,
    user_id: str | None = Query(default=None, max_length=128),
) -> FileResponse:
    return await attachment_file_response(attachment_id=attachment_id, user_id=user_id)


@router.get("/sessions", response_model=ChatHistorySessionListResponse)
async def list_chat_sessions_api(current_user: UserPublic = Depends(get_current_user)) -> ChatHistorySessionListResponse:
    return await list_user_chat_sessions(current_user.id)


@router.get("/sessions/{session_id}", response_model=ChatHistorySessionDetail)
async def get_chat_session_api(
    session_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> ChatHistorySessionDetail:
    return await get_user_chat_session(user_id=current_user.id, session_id=session_id)


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_chat_session_api(
    session_id: str,
    current_user: UserPublic = Depends(get_current_user),
) -> None:
    await delete_user_chat_session(user_id=current_user.id, session_id=session_id)
