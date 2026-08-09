from __future__ import annotations

from typing import Any


NEGATIVE_RELATION_PATTERNS = [
    "{term}不推荐",
    "不推荐{term}",
    "不建议{term}",
    "不适合{term}",
    "{term}不适合",
    "{term}慎用",
    "{term}易闷痘",
    "{term}容易闷痘",
    "{term}不友好",
    "{term}不友善",
    "厚重闷痘",
    "厚重易闷",
    "容易搓泥",
    "{term}易搓泥",
    "{term}负担重",
]


def active_profile_constraints(recommendation_signals: dict[str, Any] | None) -> dict[str, Any]:
    memory = (recommendation_signals or {}).get("memory") or {}
    constraints = memory.get("constraints") or {}
    preferences = [str(item).strip() for item in constraints.get("preferences") or [] if str(item).strip()]
    return {"profile_terms": preferences}


def find_profile_conflicts(
    *,
    product: Any,
    evidence: list[Any],
    recommendation_signals: dict[str, Any] | None,
    analysis: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    profile_terms = active_profile_constraints(recommendation_signals).get("profile_terms") or []
    if not profile_terms:
        return []

    text = _item_text(product, evidence)
    conflicts: list[dict[str, Any]] = []
    for term in profile_terms:
        marker = _find_negative_relation(text, term)
        if marker:
            conflicts.append(
                {
                    "type": "profile_conflict",
                    "profile": term,
                    "marker": marker,
                    "severity": "hard",
                }
            )
    return conflicts


def text_has_profile_contradiction(text: str, recommendation_signals: dict[str, Any] | None) -> bool:
    profile_terms = active_profile_constraints(recommendation_signals).get("profile_terms") or []
    return any(_find_negative_relation(text, term) for term in profile_terms)


def _find_negative_relation(text: str, term: str) -> str | None:
    if not term:
        return None
    compact_text = text.replace(" ", "")
    compact_term = term.replace(" ", "")
    for pattern in NEGATIVE_RELATION_PATTERNS:
        marker = pattern.format(term=compact_term)
        if marker and marker in compact_text:
            return marker
    return None


def _item_text(product: Any, evidence: list[Any]) -> str:
    product_payload = product if isinstance(product, dict) else {}
    fields = [
        product_payload.get("name") if product_payload else getattr(product, "name", ""),
        product_payload.get("category") if product_payload else getattr(product, "category", ""),
        product_payload.get("description") if product_payload else getattr(product, "description", ""),
        product_payload.get("attributes") if product_payload else getattr(product, "attributes", ""),
    ]
    for piece in evidence[:5]:
        fields.append(piece.get("content") if isinstance(piece, dict) else getattr(piece, "content", ""))
    return " ".join(str(item or "") for item in fields)
