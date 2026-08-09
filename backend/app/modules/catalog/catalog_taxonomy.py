from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any


CONFIG_PATH = Path(__file__).with_name("taxonomy_config.json")


@lru_cache(maxsize=1)
def taxonomy_config() -> dict[str, Any]:
    with CONFIG_PATH.open("r", encoding="utf-8") as file:
        payload = json.load(file)
    return payload if isinstance(payload, dict) else {}


def normalize_category(
    value: Any,
    *,
    raw_category: Any = None,
    subcategory: Any = None,
) -> str | None:
    categories = set(_string_list(taxonomy_config().get("categories")))
    for candidate in (_blank(value), _blank(raw_category)):
        if candidate in categories:
            return candidate
    product_type = resolve_product_type(subcategory, value, raw_category)
    return product_type.get("category") if product_type else None


def resolve_product_type(*values: Any) -> dict[str, Any]:
    text = _join_values(values)
    if not text:
        return {}
    for item in _product_types():
        aliases = _string_list(item.get("aliases"))
        subcategory = _blank(item.get("subcategory"))
        name = _blank(item.get("name"))
        candidates = [term for term in [subcategory, name, *aliases] if term]
        if any(term and term in text for term in candidates):
            return _product_type_payload(item)
    return {}


def product_type_by_id(value: Any) -> dict[str, Any]:
    target = _blank(value)
    if not target:
        return {}
    for item in _product_types():
        if target in {_blank(item.get("id")), _blank(item.get("name"))}:
            return _product_type_payload(item)
    return resolve_product_type(target)


def core_product_terms_for(*values: Any) -> list[str]:
    product_type = resolve_product_type(*values)
    return _string_list(product_type.get("aliases")) if product_type else []


def taxonomy_path_for(*values: Any) -> list[str]:
    product_type = resolve_product_type(*values)
    return _string_list(product_type.get("taxonomy_path")) if product_type else []


def product_type_matches_text(product_type: dict[str, Any], *values: Any) -> bool:
    if not product_type:
        return True
    text = _join_values(values)
    aliases = _string_list(product_type.get("aliases"))
    taxonomy_path = _string_list(product_type.get("taxonomy_path"))
    taxonomy_leaf = taxonomy_path[-1:] if taxonomy_path else []
    return any(term and term in text for term in [*aliases, *taxonomy_leaf])


def blocked_product_type_matches(product_type: dict[str, Any], *values: Any) -> list[str]:
    if not product_type:
        return []
    text = _join_values(values)
    blocked = _string_list(product_type.get("blocked_product_types") or product_type.get("blocked_aliases"))
    return [term for term in blocked if term and term in text]


def constraint_terms(name: str) -> list[str]:
    groups = taxonomy_config().get("constraint_terms")
    if not isinstance(groups, dict):
        return []
    return _string_list(groups.get(name))


def _product_types() -> list[dict[str, Any]]:
    value = taxonomy_config().get("product_types")
    return value if isinstance(value, list) else []


def _product_type_payload(item: dict[str, Any]) -> dict[str, Any]:
    aliases = _string_list(item.get("aliases"))
    blocked = _string_list(item.get("blocked_aliases") or item.get("blocked_product_types"))
    return {
        "core_product_type": _blank(item.get("name") or item.get("id")),
        "core_product_type_id": _blank(item.get("id")),
        "core_product_aliases": aliases,
        "must_match_product_type": bool(item.get("must_match", True)),
        "taxonomy_path": _string_list(item.get("taxonomy_path")),
        "category": _blank(item.get("category")),
        "subcategory": _blank(item.get("subcategory")),
        "blocked_product_types": blocked,
        "allowed_product_type_aliases": aliases,
        "default_constraint_strength": _blank(item.get("default_constraint_strength")) or "hard",
    }


def _join_values(values: tuple[Any, ...]) -> str:
    parts: list[str] = []
    for value in values:
        if value in (None, "", [], {}):
            continue
        if isinstance(value, dict):
            parts.extend(str(item or "") for item in value.values())
        elif isinstance(value, (list, tuple, set)):
            parts.extend(str(item or "") for item in value)
        else:
            parts.append(str(value))
    return " ".join(part.strip() for part in parts if part and part.strip())


def _string_list(value: Any) -> list[str]:
    if isinstance(value, list):
        values = value
    elif value in (None, ""):
        values = []
    else:
        values = [value]
    result: list[str] = []
    for item in values:
        text = str(item or "").strip()
        if text and text not in result:
            result.append(text)
    return result


def _blank(value: Any) -> str | None:
    text = str(value or "").strip()
    return text or None
