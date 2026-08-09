from __future__ import annotations

import base64
import hashlib
from io import BytesIO
import json
import logging
import time
from typing import Any
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.core.config import get_settings
from app.modules.chat.attachment_service import local_attachment_data_url_from_url
from app.modules.chat.url_service import normalize_external_image_url

logger = logging.getLogger(__name__)
_image_understanding_cache: dict[str, tuple[float, dict[str, Any]]] = {}
_IMAGE_UNDERSTANDING_CACHE_TTL_SECONDS = 300.0


class ImageUnderstandingResult(BaseModel):
    visual_terms: list[str] = Field(default_factory=list)
    visual_attributes: dict[str, Any] = Field(default_factory=dict)
    image_intent: str | None = None
    same_product_likelihood: float | None = Field(default=None, ge=0.0, le=1.0)
    style_summary: str | None = None


async def understand_product_images(
    *,
    user_message: str,
    image_refs: list[str],
) -> dict[str, Any]:
    """Extract recall-only visual signals from image URLs.

    The returned values are retrieval hints. They are not product facts.
    """

    model_refs, display_refs = _valid_image_refs(image_refs)
    if not model_refs:
        return _disabled_result(reason="no_supported_image_refs")

    settings = get_settings()
    if not settings.enable_image_understanding:
        return _disabled_result(reason="disabled", image_refs=display_refs)
    if (
        not settings.vision_llm_base_url.strip()
        or not settings.vision_llm_api_key.strip()
        or not settings.vision_llm_model.strip()
    ):
        return _disabled_result(reason="missing_vision_llm_config", image_refs=display_refs)

    cache_key = _image_understanding_cache_key(user_message=user_message, image_refs=model_refs)
    cached = _get_cached_image_understanding(cache_key)
    if cached is not None:
        return {**cached, "source": "vision_llm_cache"}

    try:
        payload = await _complete_visual_json(user_message=user_message, image_refs=model_refs)
        result = ImageUnderstandingResult.model_validate(_coerce_visual_payload(payload))
    except (httpx.HTTPError, ValidationError, json.JSONDecodeError, KeyError, TypeError) as exc:
        logger.warning(
            "Image understanding failed; continuing with vector recall only error_code=%s image_ref_count=%s: %s",
            exc.__class__.__name__,
            len(model_refs),
            exc,
        )
        return {
            **_unused_result(reason="vision_llm_failed", image_refs=display_refs, enabled=True, source="vision_llm"),
            "error_code": exc.__class__.__name__,
            "error": f"{exc.__class__.__name__}: {str(exc)[:160]}",
        }

    visual_terms = _unique_terms(result.visual_terms)[:16]
    visual_attributes = _clean_visual_attributes(result.visual_attributes)
    response = {
        "enabled": True,
        "used": True,
        "image_refs": display_refs,
        "visual_terms": visual_terms,
        "visual_attributes": visual_attributes,
        "image_intent": _normalize_image_intent(result.image_intent),
        "same_product_likelihood": result.same_product_likelihood,
        "style_summary": (result.style_summary or "").strip()[:160] or None,
        "source": "vision_llm",
    }
    _image_understanding_cache[cache_key] = (time.time(), response)
    return response


async def _complete_visual_json(*, user_message: str, image_refs: list[str]) -> Any:
    settings = get_settings()
    endpoint = _chat_completions_endpoint(settings.vision_llm_base_url)
    headers = {
        "Authorization": f"Bearer {settings.vision_llm_api_key}",
        "Content-Type": "application/json",
    }
    messages = [
        {
            "role": "system",
            "content": (
                "You extract visual retrieval hints for an ecommerce shopping RAG system. "
                "Return JSON only. Do not identify exact products, brands, prices, stock, "
                "materials, or attributes as facts. Visual terms are recall hints only.\n\n"
                "Strict output format requirements:\n"
                "You must output exactly one valid JSON object. Never output a JSON array/list, "
                "markdown, code fences, or explanatory text. The object must include visual_terms "
                "and intent in this shape:\n"
                '{"visual_terms":["特征1","特征2"],"intent":"same_product"}\n'
                'If no product is visible, output exactly {"visual_terms":[],"intent":"none"}.'
            ),
        },
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(
                        {
                            "user_message": user_message,
                            "task": "Extract recall-only visual signals from the attached product/style images.",
                            "schema": {
                                "visual_terms": [
                                    "short Chinese visual recall words such as color, style, shape, scene"
                                ],
                                "intent": "same_product|similar_style|visual_attribute|none",
                                "visual_attributes": {
                                    "colors": ["recall-only colors"],
                                    "style": ["recall-only styles"],
                                    "shape": ["recall-only shapes"],
                                    "material": ["uncertain material hints only"],
                                    "scene": ["usage or scene hints"],
                                },
                                "image_intent": "same_product|similar_style|visual_attribute|null",
                                "same_product_likelihood": "0..1",
                                "style_summary": "short Chinese summary of visible style only",
                            },
                        },
                        ensure_ascii=False,
                    ),
                },
                *[{"type": "image_url", "image_url": {"url": url}} for url in image_refs],
            ],
        },
    ]
    payload: dict[str, Any] = {
        "model": settings.vision_llm_model,
        "messages": messages,
        "temperature": 0,
        "stream": False,
        "response_format": {"type": "json_object"},
    }
    timeout = httpx.Timeout(float(settings.vision_llm_timeout_seconds))
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(endpoint, headers=headers, json=payload)
        if response.status_code >= 400 and _json_mode_unsupported(response.text):
            fallback_payload = dict(payload)
            fallback_payload.pop("response_format", None)
            response = await client.post(endpoint, headers=headers, json=fallback_payload)
        response.raise_for_status()
    content = _parse_message_content(response.json())
    return json.loads(_extract_json_object(content))


def _disabled_result(*, reason: str, image_refs: list[str] | None = None) -> dict[str, Any]:
    return _unused_result(reason=reason, image_refs=image_refs, enabled=False, source="none")


def _unused_result(
    *,
    reason: str,
    image_refs: list[str] | None = None,
    enabled: bool,
    source: str,
) -> dict[str, Any]:
    return {
        "enabled": enabled,
        "used": False,
        "reason": reason,
        "image_refs": image_refs or [],
        "visual_terms": [],
        "visual_attributes": {},
        "image_intent": None,
        "same_product_likelihood": None,
        "style_summary": None,
        "source": source,
    }


def _coerce_visual_payload(payload: Any) -> dict[str, Any]:
    if isinstance(payload, list):
        terms = _unique_terms(payload)
        return {
            "visual_terms": terms,
            "visual_attributes": {},
            "image_intent": "same_product" if terms else None,
        }
    if not isinstance(payload, dict):
        raise TypeError("vision response must be a JSON object or array")

    data = dict(payload)
    if "image_intent" not in data and "intent" in data:
        data["image_intent"] = data.get("intent")
    intent = str(data.get("image_intent") or "").strip().lower()
    if intent in {"", "none", "null", "no_product", "not_product"}:
        data["image_intent"] = None

    terms = data.get("visual_terms")
    if terms is None:
        data["visual_terms"] = []
    elif not isinstance(terms, list):
        data["visual_terms"] = [terms]

    if not isinstance(data.get("visual_attributes"), dict):
        data["visual_attributes"] = {}
    return data


def _valid_image_refs(values: list[str]) -> tuple[list[str], list[str]]:
    model_refs: list[str] = []
    display_refs: list[str] = []

    for value in values or []:
        text = str(value or "").strip()
        if not text:
            continue

        # 1. 已经是 data URL，直接传给视觉模型
        if text.startswith("data:image/"):
            url = text

        else:
            # 2. 优先使用你项目里已有的本地附件转换函数
            data_url = local_attachment_data_url_from_url(text)

            # 3. 如果已有函数没转成功，再用当前文件里的兜底解析
            if not data_url:
                local_path = _attachment_url_to_local_path(text)
                if local_path:
                    data_url = _image_file_to_data_url(local_path)

            # 4. 如果能转 data URL，就用 data URL
            if data_url:
                url = data_url
            else:
                # 5. 外部图片 URL 才允许直接传给视觉模型
                normalized = normalize_external_image_url(text)

                # 关键：localhost / 127.0.0.1 不允许直接传给远程视觉模型
                if normalized and _is_localhost_url(normalized):
                    logger.warning(
                        "Skip localhost image url for vision model because it cannot be fetched remotely: %s",
                        _safe_image_ref_for_log(normalized),
                    )
                    continue

                url = normalized

        if not url or url in model_refs:
            continue

        if url.startswith(("http://", "https://", "data:image/")):
            model_refs.append(url)
            display_refs.append(_display_image_ref(original=text, model_ref=url))

    # 诊断日志：确认真正传给模型的是 data URL 还是 http URL
    logger.warning(
        "Vision image refs normalized: %s",
        [_safe_image_ref_for_log(ref) for ref in model_refs[:3]],
    )

    return model_refs[:3], display_refs[:3]


def _display_image_ref(*, original: str, model_ref: str) -> str:
    if model_ref.startswith("data:image/"):
        return original if original and not original.startswith("data:image/") else "data:image/*;base64,<redacted>"
    return model_ref


def _clean_visual_attributes(value: dict[str, Any]) -> dict[str, list[str]]:
    if not isinstance(value, dict):
        return {}
    cleaned: dict[str, list[str]] = {}
    for key, raw in value.items():
        terms = _unique_terms(raw if isinstance(raw, list) else [raw])
        if terms:
            cleaned[str(key).strip()] = terms[:8]
    return cleaned


def _unique_terms(values: list[Any]) -> list[str]:
    result: list[str] = []
    for value in values or []:
        text = str(value or "").strip()
        if text and text not in result:
            result.append(text)
    return result


def _normalize_image_intent(value: str | None) -> str | None:
    text = str(value or "").strip()
    return text if text in {"same_product", "similar_style", "visual_attribute"} else None


def _parse_message_content(payload: dict[str, Any]) -> str:
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise KeyError("choices")
    message = choices[0].get("message") or {}
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise KeyError("message.content")
    return content.strip()


def _json_mode_unsupported(body: str) -> bool:
    normalized = body.lower()
    return "response_format" in normalized and ("not valid" in normalized or "not supported" in normalized)


def _chat_completions_endpoint(base_url: str) -> str:
    base = str(base_url or "").strip().rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return f"{base}/chat/completions"


def _extract_json_object(content: str) -> str:
    stripped = content.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`").strip()
        if stripped.lower().startswith("json"):
            stripped = stripped[4:].strip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start >= 0 and end > start:
        return stripped[start : end + 1]
    start = stripped.find("[")
    end = stripped.rfind("]")
    if start >= 0 and end > start:
        return stripped[start : end + 1]
    return stripped


def _attachment_url_to_local_path(ref: str) -> Path | None:
    parsed = urlparse(ref)

    if "/api/chat/attachments/" not in parsed.path:
        return None

    attachment_id = parsed.path.rstrip("/").split("/")[-1].strip()
    user_id = (parse_qs(parsed.query).get("user_id") or [""])[0].strip()

    if not attachment_id or not user_id:
        return None

    # 防止路径穿越
    if "/" in attachment_id or "\\" in attachment_id or ".." in attachment_id:
        return None
    if "/" in user_id or "\\" in user_id or ".." in user_id:
        return None

    roots = [
        Path.cwd() / "var" / "chat_attachments",
        Path(__file__).resolve().parents[3] / "var" / "chat_attachments",
    ]

    suffixes = [".jpg", ".jpeg", ".png", ".webp"]

    for root in roots:
        for suffix in suffixes:
            candidate = root / user_id / f"{attachment_id}{suffix}"
            if candidate.exists() and candidate.is_file():
                return candidate

    logger.warning(
        "Attachment url matched but local file not found. attachment_id=%s user_id=%s roots=%s",
        attachment_id,
        user_id,
        [str(root) for root in roots],
    )
    return None


def _image_file_to_data_url(path: Path) -> str | None:
    try:
        raw = path.read_bytes()
    except Exception as exc:
        logger.warning("Failed to read image file %s: %s", path, exc)
        return None

    compressed = _compress_image_bytes(raw)
    if compressed is not None:
        raw = compressed
        mime = "image/jpeg"
    else:
        suffix = path.suffix.lower()
        mime = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
        }.get(suffix, "image/jpeg")

    encoded = base64.b64encode(raw).decode("utf-8")
    return f"data:{mime};base64,{encoded}"


def _compress_image_bytes(raw: bytes) -> bytes | None:
    try:
        from PIL import Image
    except Exception:
        return None
    try:
        with Image.open(BytesIO(raw)) as image:
            image = image.convert("RGB")
            image.thumbnail((1024, 1024))
            output = BytesIO()
            image.save(output, format="JPEG", quality=80, optimize=True)
            return output.getvalue()
    except Exception as exc:
        logger.warning("Failed to compress image for vision model: %s", exc)
        return None


def _is_localhost_url(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return host in {"127.0.0.1", "localhost", "0.0.0.0", "::1"}


def _safe_image_ref_for_log(ref: str) -> str:
    if ref.startswith("data:image/"):
        return "data:image/*;base64,<redacted>"

    parsed = urlparse(ref)
    if parsed.query:
        return parsed._replace(query="<redacted>").geturl()

    return ref[:200]


def _image_understanding_cache_key(*, user_message: str, image_refs: list[str]) -> str:
    digest = hashlib.sha256()
    digest.update(str(user_message or "").encode("utf-8"))
    for ref in image_refs:
        digest.update(b"\0")
        digest.update(str(ref or "").encode("utf-8"))
    return digest.hexdigest()


def _get_cached_image_understanding(key: str) -> dict[str, Any] | None:
    cached = _image_understanding_cache.get(key)
    if cached is None:
        return None
    created_at, payload = cached
    if time.time() - created_at > _IMAGE_UNDERSTANDING_CACHE_TTL_SECONDS:
        _image_understanding_cache.pop(key, None)
        return None
    return dict(payload)
