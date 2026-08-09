from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any
from uuid import UUID

from app.agent.services.recommendation_domain_service import (
    current_domain_from_analysis,
    domains_match,
    filter_terms_for_domain,
    infer_preference_domains,
    infer_recommendation_domain,
)
from app.modules.memory.schemas import UserPreference


@dataclass(slots=True)
class PreferenceCandidate:
    key: str
    value: dict[str, Any]
    confidence: float = 1.0
    source: str = "explicit"


@dataclass(slots=True)
class MemorySnapshot:
    preferences: list[UserPreference] = field(default_factory=list)
    episodic_memories: list[dict[str, Any]] = field(default_factory=list)
    applied_filters: dict[str, Any] = field(default_factory=dict)


def extract_preference_candidates(message: str) -> list[PreferenceCandidate]:
    text = message.strip()
    if not text:
        return []

    candidates: list[PreferenceCandidate] = []
    message_domain = infer_recommendation_domain(text=text)
    domain_tags = [message_domain] if message_domain != "general" else []

    excluded_term = _extract_excluded_term(text)
    if excluded_term:
        candidates.append(
            PreferenceCandidate(
                key=f"exclude_term:{excluded_term}",
                value={
                    "type": "exclude_term",
                    "term": excluded_term,
                    "domain_tags": domain_tags,
                    "constraint_kind": "soft_exclude",
                },
                source="explicit",
            )
        )

    skin_type = _extract_skin_type(text)
    if skin_type:
        candidates.append(
            PreferenceCandidate(
                key="skin_type",
                value={
                    "type": "skin_type",
                    "value": skin_type,
                    "domain_tags": domain_tags,
                    "constraint_kind": "soft_boost",
                },
                source="explicit",
            )
        )

    budget = _extract_budget_range(text)
    if budget:
        budget_value: dict[str, Any] = {
            "type": "budget_range",
            **budget,
            "text": text,
            "domain_tags": domain_tags,
            "constraint_kind": "hard_default" if domain_tags else "soft_boost",
        }
        if domain_tags:
            budget_value["budgets"] = {
                message_domain: {
                    "min": budget.get("min_price"),
                    "max": budget.get("max_price"),
                }
            }
        candidates.append(
            PreferenceCandidate(
                key="budget_range",
                value=budget_value,
                confidence=0.85,
                source="explicit",
            )
        )

    return candidates


def apply_preferences_to_analysis(
    analysis: dict[str, Any],
    preferences: list[PreferenceCandidate | UserPreference | dict[str, Any]],
    memories: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    updated = {**analysis}
    signals = build_memory_recommendation_signals(analysis, preferences, memories or [])
    constraints = signals.get("constraints") or {}

    if constraints.get("preferences"):
        updated["preferences"] = _unique([*(updated.get("preferences") or []), *constraints["preferences"]])
    if constraints.get("soft_excluded_terms") and all(isinstance(item, PreferenceCandidate) for item in preferences):
        updated["excluded_terms"] = _unique(
            [*(updated.get("excluded_terms") or []), *constraints["soft_excluded_terms"]]
        )

    recommendation_signals = dict(updated.get("recommendation_signals") or {})
    recommendation_signals["memory"] = signals
    updated["recommendation_signals"] = recommendation_signals
    if signals.get("applied_keys"):
        updated["applied_preference_keys"] = signals["applied_keys"]
    return updated


def build_memory_recommendation_signals(
    analysis: dict[str, Any],
    preferences: list[PreferenceCandidate | UserPreference | dict[str, Any]],
    memories: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    soft_excluded_terms: list[str] = []
    user_preferences = list(analysis.get("preferences") or [])
    query_boost_terms: list[str] = []
    explanations: list[str] = []
    applied_keys: list[str] = []
    dropped_terms: list[str] = []
    dropped_keys: list[str] = []
    current_domain = current_domain_from_analysis(analysis)
    default_min_price: Any = None
    default_max_price: Any = None
    budgets_by_domain: dict[str, dict[str, Any]] = {}

    for preference in preferences:
        key, value = _preference_key_value(preference)
        domains = infer_preference_domains(key=key, value=value)
        preference_type = str(value.get("type") or "").strip()
        if preference_type == "budget_range":
            budget_domain, min_price, max_price = _budget_for_current_domain(value, current_domain, domains)
            if budget_domain is None:
                dropped_keys.append(key)
                dropped_terms.extend(_preference_terms(value))
                continue
            budgets_by_domain[budget_domain] = {"min": min_price, "max": max_price}
            if analysis.get("min_price") is None and min_price is not None:
                default_min_price = min_price
            if analysis.get("max_price") is None and max_price is not None:
                default_max_price = max_price
            applied_keys.append(key)
            if min_price is not None or max_price is not None:
                explanations.append("已参考你在这一类商品里的常用预算，但不会覆盖本轮明确预算")
            continue

        if not domains_match(current_domain, domains):
            dropped_keys.append(key)
            dropped_terms.extend(_preference_terms(value))
            continue

        if preference_type == "exclude_term":
            term = str(value.get("term") or value.get("value") or "").strip()
            if term:
                soft_excluded_terms.append(term)
                applied_keys.append(key)
                explanations.append(f"已参考你不喜欢“{term}”的长期偏好，但不会覆盖本轮明确需求")
        elif preference_type == "skin_type":
            skin_type = str(value.get("value") or value.get("term") or "").strip()
            if skin_type:
                _append_unique(user_preferences, skin_type)
                query_boost_terms.extend(_skin_type_terms(skin_type))
                applied_keys.append(key)
                explanations.append(f"已参考你的肤质偏好：{skin_type}")
        elif value.get("text"):
            text = str(value.get("text") or "").strip()
            if text:
                query_boost_terms.append(text)
                applied_keys.append(key)

    avoid_high_price = _memories_say_expensive(memories or [])
    if avoid_high_price:
        explanations.append("参考你之前觉得价格偏高的反馈，优先避开高价选择")

    query_boost_terms, dropped_boost_terms = filter_terms_for_domain(query_boost_terms, current_domain)
    dropped_terms.extend(dropped_boost_terms)

    return {
        "domain": current_domain,
        "constraints": {
            "soft_excluded_terms": _unique(soft_excluded_terms),
            "preferences": _unique(user_preferences),
            "default_min_price": default_min_price,
            "default_max_price": default_max_price,
            "budgets": budgets_by_domain,
            "avoid_high_price": avoid_high_price,
        },
        "query_boost_terms": _unique(query_boost_terms),
        "applied_terms": _unique([*soft_excluded_terms, *user_preferences, *query_boost_terms]),
        "dropped_terms": _unique(dropped_terms),
        "dropped_keys": _unique(dropped_keys),
        "default_budget": {"min_price": default_min_price, "max_price": default_max_price}
        if default_min_price is not None or default_max_price is not None
        else None,
        "explanations": _unique(explanations),
        "applied_keys": _unique(applied_keys),
    }


def should_write_episodic_summary(message_count: int) -> bool:
    return message_count >= 6 and message_count % 6 == 0


def summarize_recent_turns(turns: list[dict[str, Any]], *, max_chars: int = 500) -> str:
    parts = []
    for turn in turns[-10:]:
        role = str(turn.get("role") or "")
        content = str(turn.get("content") or "").strip()
        if content:
            parts.append(f"{role}: {content}")
    return "\n".join(parts)[:max_chars]


async def save_explicit_preferences(*, user_id: UUID | None, message: str, upsert_preference) -> list[dict[str, Any]]:
    if user_id is None:
        return []
    saved = []
    for candidate in extract_preference_candidates(message):
        saved.append(
            await upsert_preference(
                user_id=user_id,
                key=candidate.key,
                value=candidate.value,
                confidence=candidate.confidence,
                source=candidate.source,
            )
        )
    return saved


def _extract_excluded_term(text: str) -> str | None:
    patterns = [
        r"记住我不喜欢(.+)",
        r"我不喜欢(.+)",
        r"以后不要(.+)",
        r"不考虑(.+)",
        r"不要含(.+)",
        r"不含(.+)",
        r"排除(.+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return _clean_term(match.group(1))
    return None


def _extract_skin_type(text: str) -> str | None:
    for value in ["油皮", "干皮", "混油皮", "敏感肌", "中性皮"]:
        if value in text and any(prefix in text for prefix in ["肤质", "我是", "皮肤", "记住"]):
            return value
    return None


def _extract_budget_range(text: str) -> dict[str, Any] | None:
    match = re.search(r"(\d+)\s*(?:-|到|至|~|～)\s*(\d+)", text)
    if match:
        return {"min_price": int(match.group(1)), "max_price": int(match.group(2))}
    match = re.search(r"(\d+)\s*(?:以内|以下|之内)", text)
    if match:
        return {"max_price": int(match.group(1))}
    return None


def _clean_term(value: str) -> str:
    term = value.strip(" ，。？！的商品产品")
    term = re.split(r"[，。？！\s]|我是|我的|预算", term, maxsplit=1)[0]
    for prefix in ["含", "有", "带"]:
        if term.startswith(prefix):
            term = term[len(prefix) :]
    return term.strip()


def _preference_key_value(preference: PreferenceCandidate | UserPreference | dict[str, Any]) -> tuple[str, dict[str, Any]]:
    if isinstance(preference, PreferenceCandidate):
        return preference.key, preference.value
    if isinstance(preference, UserPreference):
        return preference.key, preference.value
    key = str(preference.get("key") or "")
    value = preference.get("value") or {}
    return key, value if isinstance(value, dict) else {}


def _skin_type_terms(skin_type: str) -> list[str]:
    if "油" in skin_type:
        return ["清爽", "控油", "不油腻"]
    if "干" in skin_type:
        return ["补水", "保湿", "滋润"]
    if "敏感" in skin_type:
        return ["温和", "低刺激", "修护"]
    return [skin_type]


def _preference_terms(value: dict[str, Any]) -> list[str]:
    result: list[str] = []
    for key in ["term", "value", "text"]:
        raw = value.get(key)
        if raw not in (None, ""):
            result.append(str(raw))
    if value.get("min_price") is not None or value.get("max_price") is not None:
        result.append(f"budget:{value.get('min_price')}-{value.get('max_price')}")
    return result


def _budget_for_current_domain(
    value: dict[str, Any],
    current_domain: str,
    domains: list[str],
) -> tuple[str | None, Any, Any]:
    if not current_domain or current_domain == "general":
        return None, None, None
    budgets = value.get("budgets")
    if isinstance(budgets, dict):
        domain_budget = budgets.get(current_domain)
        if isinstance(domain_budget, dict):
            min_price = domain_budget.get("min", domain_budget.get("min_price"))
            max_price = domain_budget.get("max", domain_budget.get("max_price"))
            if min_price is not None or max_price is not None:
                return current_domain, min_price, max_price
        return None, None, None

    domain_set = {str(domain) for domain in domains if str(domain)}
    if current_domain in domain_set:
        return current_domain, value.get("min_price"), value.get("max_price")
    return None, None, None


def _memories_say_expensive(memories: list[dict[str, Any]]) -> bool:
    for memory in memories:
        text = " ".join(
            [
                str(memory.get("content") or ""),
                str(memory.get("summary") or ""),
                str(memory.get("structured_data") or ""),
            ]
        )
        if any(word in text for word in ["嫌贵", "太贵", "价格高", "超预算", "贵了"]):
            return True
    return False


def _append_unique(values: list[str], value: str) -> None:
    if value and value not in values:
        values.append(value)


def _unique(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value).strip()
        if text and text not in result:
            result.append(text)
    return result
