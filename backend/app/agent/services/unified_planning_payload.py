from __future__ import annotations

from typing import Any


def sanitize_unified_payload(payload: dict[str, Any]) -> dict[str, Any]:
    cleaned = _sanitize_value(payload)
    if isinstance(cleaned, dict):
        if _is_missing(cleaned.get("shopping_intent")):
            cleaned["shopping_intent"] = "none"
        if _is_missing(cleaned.get("static_type")):
            cleaned["static_type"] = "none"
        search_plan = cleaned.get("search_plan")
        if isinstance(search_plan, dict):
            for key in [
                "preferences",
                "excluded_terms",
                "boost_terms",
                "query_expansion_terms",
                "recall_terms",
                "retrieval_focus",
                "core_product_aliases",
                "taxonomy_path",
                "blocked_product_types",
                "allowed_product_type_aliases",
                "hard_constraints",
                "soft_constraints",
                "negative_constraints",
                "inferred_constraints",
                "relaxable_constraints",
                "non_relaxable_constraints",
            ]:
                search_plan[key] = _list_value(search_plan.get(key))
            if not isinstance(search_plan.get("attributes"), dict):
                search_plan["attributes"] = {}
        execution_plan = cleaned.get("execution_plan")
        if isinstance(execution_plan, dict):
            if _is_missing(execution_plan.get("search_tool")):
                execution_plan["search_tool"] = "none"
            if _is_missing(execution_plan.get("memory_mode")):
                execution_plan["memory_mode"] = "skip"
            if _is_missing(execution_plan.get("image_intent")):
                execution_plan["image_intent"] = "none"
    return cleaned if isinstance(cleaned, dict) else {}


def _sanitize_value(value: Any) -> Any:
    if _is_nullish(value):
        return None
    if isinstance(value, dict):
        return {key: _sanitize_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_sanitize_value(item) for item in value if not _is_nullish(item)]
    return value


def _list_value(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return [item for item in value if item is not None and str(item).strip()]
    return [value] if str(value).strip() else []


def _is_nullish(value: Any) -> bool:
    return isinstance(value, str) and value.strip().lower() in {"null", "none", "nil"}


def _is_missing(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip().lower() in {"", "null", "none", "nil"})
