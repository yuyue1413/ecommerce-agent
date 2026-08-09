from __future__ import annotations

import base64
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, unquote, urlsplit
from uuid import uuid4

from fastapi import HTTPException
from fastapi.responses import FileResponse

from app.core.config import BACKEND_ROOT, get_settings
from app.modules.chat.schemas import ChatAttachment


_SAFE_ID = re.compile(r"^[a-zA-Z0-9_.-]+$")
_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}


async def save_chat_attachment(
    *,
    base_url: str,
    content: bytes,
    filename: str | None,
    mime_type: str | None,
    user_id: str | None,
) -> ChatAttachment:
    settings = get_settings()
    if not content:
        raise HTTPException(status_code=400, detail={"code": "EMPTY_ATTACHMENT", "message": "Attachment is empty"})
    if len(content) > settings.chat_attachment_max_bytes:
        raise HTTPException(
            status_code=413,
            detail={"code": "ATTACHMENT_TOO_LARGE", "message": "Attachment exceeds the configured size limit"},
        )

    clean_mime = (mime_type or _mime_from_filename(filename) or "application/octet-stream").split(";", 1)[0].strip()
    if not clean_mime.startswith("image/"):
        raise HTTPException(
            status_code=400,
            detail={"code": "UNSUPPORTED_ATTACHMENT_TYPE", "message": "Only image attachments are supported"},
        )

    attachment_id = uuid4().hex
    ext = _EXTENSIONS.get(clean_mime, _extension_from_filename(filename) or ".img")
    root = _storage_root()
    user_dir = root / _safe_user_segment(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)
    file_path = user_dir / f"{attachment_id}{ext}"
    meta_path = user_dir / f"{attachment_id}.json"
    file_path.write_bytes(content)
    attachment = ChatAttachment(
        id=attachment_id,
        type="image",
        url=f"{base_url.rstrip('/')}/api/chat/attachments/{attachment_id}?user_id={_safe_user_segment(user_id)}",
        mime_type=clean_mime,
        source="upload",
    )
    meta_path.write_text(
        json.dumps(
            {
                "id": attachment.id,
                "filename": filename,
                "mime_type": clean_mime,
                "path": file_path.name,
                "user_id": _safe_user_segment(user_id),
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return attachment


async def attachment_file_response(*, attachment_id: str, user_id: str | None) -> FileResponse:
    if not _SAFE_ID.fullmatch(attachment_id):
        raise HTTPException(status_code=404, detail={"code": "ATTACHMENT_NOT_FOUND", "message": "Attachment not found"})
    user_dir = _storage_root() / _safe_user_segment(user_id)
    meta_path = user_dir / f"{attachment_id}.json"
    if not meta_path.exists():
        raise HTTPException(status_code=404, detail={"code": "ATTACHMENT_NOT_FOUND", "message": "Attachment not found"})
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    file_path = (user_dir / str(metadata.get("path") or "")).resolve()
    if not _is_relative_to(file_path, user_dir.resolve()) or not file_path.exists():
        raise HTTPException(status_code=404, detail={"code": "ATTACHMENT_NOT_FOUND", "message": "Attachment not found"})
    return FileResponse(path=file_path, media_type=metadata.get("mime_type") or "application/octet-stream")


def local_attachment_data_url_from_url(value: str) -> str | None:
    parsed = urlsplit(str(value or "").strip())
    path = parsed.path or str(value or "").strip()
    parts = [unquote(part) for part in path.strip("/").split("/") if part]
    try:
        attachment_index = parts.index("attachments")
        attachment_id = parts[attachment_index + 1]
    except (ValueError, IndexError):
        return None

    query = parse_qs(parsed.query)
    user_id = (query.get("user_id") or [None])[0]
    return local_attachment_data_url(attachment_id=attachment_id, user_id=user_id)


def local_attachment_data_url(*, attachment_id: str, user_id: str | None) -> str | None:
    if not _SAFE_ID.fullmatch(str(attachment_id or "")):
        return None
    user_dir = _storage_root() / _safe_user_segment(user_id)
    meta_path = user_dir / f"{attachment_id}.json"
    if not meta_path.exists():
        return None

    try:
        metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        mime_type = str(metadata.get("mime_type") or "application/octet-stream").split(";", 1)[0].strip()
        if not mime_type.startswith("image/"):
            return None

        file_path = (user_dir / str(metadata.get("path") or "")).resolve()
        if not _is_relative_to(file_path, user_dir.resolve()) or not file_path.exists():
            return None
        content = file_path.read_bytes()
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return None
    if not content or len(content) > get_settings().chat_attachment_max_bytes:
        return None
    encoded = base64.b64encode(content).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def _storage_root() -> Path:
    raw = Path(get_settings().chat_attachment_storage_dir)
    root = raw if raw.is_absolute() else BACKEND_ROOT / raw
    root.mkdir(parents=True, exist_ok=True)
    return root.resolve()


def _safe_user_segment(user_id: str | None) -> str:
    text = str(user_id or "guest").strip()[:128]
    return re.sub(r"[^a-zA-Z0-9_.-]+", "_", text) or "guest"


def _mime_from_filename(filename: str | None) -> str | None:
    ext = _extension_from_filename(filename)
    if ext == ".jpg" or ext == ".jpeg":
        return "image/jpeg"
    if ext == ".png":
        return "image/png"
    if ext == ".webp":
        return "image/webp"
    if ext == ".gif":
        return "image/gif"
    return None


def _extension_from_filename(filename: str | None) -> str | None:
    suffix = Path(str(filename or "")).suffix.lower()
    return suffix if suffix in {".jpg", ".jpeg", ".png", ".webp", ".gif"} else None


def _is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False
