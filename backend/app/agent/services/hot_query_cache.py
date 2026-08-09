from __future__ import annotations

from typing import Any

from app.core.config import get_settings
from app.core.runtime_cache import TTLCache, fingerprint_payload, normalize_query_text


_planning_cache = TTLCache(max_size=256, default_ttl_seconds=300)
_compose_cache = TTLCache(max_size=256, default_ttl_seconds=300)
_frequency_cache = TTLCache(max_size=1024, default_ttl_seconds=600)


def get_cached_planning_payload(
    *,
    message: str,
    previous_state: dict[str, Any] | None,
    llm_complete_json: Any | None = None,
) -> dict[str, Any] | None:
    settings = get_settings()
    if not getattr(settings, "hot_query_cache_enabled", True):
        return None
    key = _planning_key(message=message, previous_state=previous_state, llm_complete_json=llm_complete_json)
    if key is None:
        return None
    return _planning_cache.get(key)


def store_planning_payload(
    *,
    message: str,
    previous_state: dict[str, Any] | None,
    payload: dict[str, Any],
    llm_complete_json: Any | None = None,
) -> None:
    settings = get_settings()
    if not getattr(settings, "hot_query_cache_enabled", True):
        return
    key = _planning_key(message=message, previous_state=previous_state, llm_complete_json=llm_complete_json)
    if key is None:
        return
    count = _frequency_cache.increment(
        f"planning:{key}",
        ttl_seconds=float(getattr(settings, "hot_query_cache_ttl_seconds", 300)),
    )
    if count < int(getattr(settings, "hot_query_cache_min_hits", 1)):
        return
    _planning_cache.max_size = int(getattr(settings, "hot_query_cache_max_size", 256))
    _planning_cache.default_ttl_seconds = float(getattr(settings, "hot_query_cache_ttl_seconds", 300))
    _planning_cache.set(key, payload)


def get_cached_compose_text(*, payload: dict[str, Any]) -> str | None:
    settings = get_settings()
    if not getattr(settings, "hot_query_cache_enabled", True):
        return None
    key = _compose_key(payload)
    cached = _compose_cache.get(key)
    return str(cached) if cached else None


def store_compose_text(*, payload: dict[str, Any], text: str) -> None:
    settings = get_settings()
    if not getattr(settings, "hot_query_cache_enabled", True):
        return
    clean_text = str(text or "").strip()
    if not clean_text:
        return
    key = _compose_key(payload)
    count = _frequency_cache.increment(
        f"compose:{key}",
        ttl_seconds=float(getattr(settings, "hot_query_cache_ttl_seconds", 300)),
    )
    if count < int(getattr(settings, "hot_query_cache_min_hits", 1)):
        return
    _compose_cache.max_size = int(getattr(settings, "hot_query_cache_max_size", 256))
    _compose_cache.default_ttl_seconds = float(getattr(settings, "hot_query_cache_ttl_seconds", 300))
    _compose_cache.set(key, clean_text)


def clear_hot_query_caches() -> None:
    _planning_cache.clear()
    _compose_cache.clear()
    _frequency_cache.clear()


def _planning_key(
    *,
    message: str,
    previous_state: dict[str, Any] | None,
    llm_complete_json: Any | None,
) -> str | None:
    if previous_state:
        return None
    normalized = normalize_query_text(message)
    if len(normalized) < 2:
        return None
    settings = get_settings()
    return fingerprint_payload(
        {
            "kind": "planning",
            "query": normalized,
            "llm_provider": getattr(settings, "llm_provider", ""),
            "llm_model": getattr(settings, "llm_model", ""),
            "llm_scope": _callable_scope(llm_complete_json),
        },
        version="hot-query-planning-v1",
    )


def _compose_key(payload: dict[str, Any]) -> str:
    normalized_payload = dict(payload or {})
    normalized_payload["query"] = normalize_query_text(str(normalized_payload.get("query") or ""))
    return fingerprint_payload(normalized_payload, version="hot-query-compose-v1")


def _callable_scope(value: Any | None) -> str:
    if value is None:
        return "none"
    func = getattr(value, "__func__", value)
    module = getattr(func, "__module__", "")
    qualname = getattr(func, "__qualname__", repr(func))
    return f"{module}.{qualname}"
