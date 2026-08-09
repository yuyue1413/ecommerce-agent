from __future__ import annotations

import json
import logging
from typing import Any, Awaitable, Callable

from app.agent.services.recommendation.domain import current_domain_from_analysis, filter_terms_for_domain
from app.agent.services.skill_loader import FEATURE_APPLICABILITY_FILTER_SKILL_PROMPT

logger = logging.getLogger(__name__)

LLMJsonFunc = Callable[[list[dict[str, str]]], Awaitable[dict[str, Any]]]


async def clean_feature_applicability(
    *,
    target_category: str | None,
    search_query: str,
    hard_constraints: dict[str, Any],
    memory_signals: dict[str, Any] | None = None,
    context_signals: dict[str, Any] | None = None,
    llm_complete_json: LLMJsonFunc | None = None,
) -> dict[str, Any]:
    """Clean memory/context features before building product search tool args."""

    memory_signals = memory_signals or {}
    context_signals = context_signals or {}
    fallback = _fallback_cleaning(
        target_category=target_category,
        search_query=search_query,
        hard_constraints=hard_constraints,
        memory_signals=memory_signals,
        context_signals=context_signals,
    )
    if llm_complete_json is None:
        return fallback
    if not fallback.get("discarded_features"):
        return fallback

    payload = {
        "target_category": target_category,
        "search_query": search_query,
        "hard_constraints": hard_constraints,
        "user_memories": memory_signals,
        "environmental_context": context_signals,
        "schema": {
            "search_query": "cleaned core query",
            "hard_constraints": ["normalized hard constraint labels"],
            "soft_boosts": ["kept soft boosts after cleanup"],
            "discarded_features": ["removed cross-domain features"],
            "reasoning": "one short sentence",
        },
    }
    try:
        payload_json = await llm_complete_json(
            [
                {"role": "system", "content": FEATURE_APPLICABILITY_FILTER_SKILL_PROMPT},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False, default=str)},
            ]
        )
        return _normalize_result(payload_json, fallback=fallback)
    except Exception as exc:  # noqa: BLE001 - feature cleaning should degrade gracefully
        logger.warning("Feature applicability filtering failed, using fallback: %s", exc)
        return fallback


def _fallback_cleaning(
    *,
    target_category: str | None,
    search_query: str,
    hard_constraints: dict[str, Any],
    memory_signals: dict[str, Any],
    context_signals: dict[str, Any],
) -> dict[str, Any]:
    domain = current_domain_from_analysis({"category": target_category, "query": search_query})
    memory_boosts, memory_dropped = filter_terms_for_domain(_signal_boost_terms(memory_signals), domain)
    context_boosts, context_dropped = filter_terms_for_domain(_signal_boost_terms(context_signals), domain)
    hard_labels = _hard_constraint_labels(hard_constraints)
    discarded = _unique(
        [*memory_dropped, *context_dropped, *_signal_dropped(memory_signals), *_signal_dropped(context_signals)]
    )

    if _signal_domain(memory_signals) == domain and domain != "general":
        hard_labels.extend([f"exclude:{term}" for term in _signal_excludes(memory_signals)])
    else:
        discarded.extend(_signal_excludes(memory_signals))

    soft_boosts = _unique([*memory_boosts, *context_boosts])
    final_query = str(target_category or search_query or "").strip() or search_query
    reasoning = (
        "仅保留与当前品类同领域且有助于检索或排序的特征，剔除跨领域噪声。"
        if soft_boosts
        else "当前没有足够适配的附加特征，因此只保留目标品类本身。"
    )
    return {
        "search_query": final_query,
        "hard_constraints": _unique(hard_labels),
        "soft_boosts": soft_boosts,
        "discarded_features": _unique(discarded),
        "reasoning": reasoning,
        "domain": domain,
        "source": "fallback",
    }


def _normalize_result(payload: dict[str, Any], *, fallback: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        return fallback
    search_query = str(payload.get("search_query") or fallback["search_query"]).strip() or fallback["search_query"]
    hard_constraints = _normalize_list(payload.get("hard_constraints")) or fallback["hard_constraints"]
    soft_boosts = _normalize_list(payload.get("soft_boosts")) or fallback["soft_boosts"]
    discarded_features = _normalize_list(payload.get("discarded_features")) or fallback["discarded_features"]
    reasoning = str(payload.get("reasoning") or fallback["reasoning"]).strip() or fallback["reasoning"]
    return {
        "search_query": search_query,
        "hard_constraints": hard_constraints,
        "soft_boosts": soft_boosts,
        "discarded_features": discarded_features,
        "reasoning": reasoning,
        "domain": payload.get("domain") or fallback.get("domain"),
        "source": "llm",
    }


def _signal_boost_terms(signal: dict[str, Any]) -> list[str]:
    terms: list[str] = []
    for term in signal.get("query_boost_terms") or []:
        text = str(term).strip()
        if text:
            terms.append(text)
    return _unique(terms)


def _signal_excludes(signal: dict[str, Any]) -> list[str]:
    terms: list[str] = []
    for term in (signal.get("constraints") or {}).get("soft_excluded_terms") or []:
        text = str(term).strip()
        if text:
            terms.append(text)
    return _unique(terms)


def _signal_domain(signal: dict[str, Any]) -> str:
    return str(signal.get("domain") or "").strip()


def _signal_dropped(signal: dict[str, Any]) -> list[str]:
    dropped: list[str] = []
    for term in signal.get("dropped_terms") or []:
        text = str(term).strip()
        if text:
            dropped.append(text)
    return _unique(dropped)


def _hard_constraint_labels(hard_constraints: dict[str, Any]) -> list[str]:
    labels: list[str] = []
    for key in ("min_price", "max_price", "brand"):
        value = hard_constraints.get(key)
        if value not in (None, ""):
            labels.append(f"{key}={value}")
    attributes = hard_constraints.get("attributes") or {}
    if isinstance(attributes, dict):
        for key, value in attributes.items():
            if value not in (None, ""):
                labels.append(f"attribute:{key}={value}")
    for term in hard_constraints.get("excluded_terms") or []:
        text = str(term).strip()
        if text:
            labels.append(f"exclude:{text}")
    return _unique(labels)


def _normalize_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in value:
        text = str(item).strip()
        if text and text not in result:
            result.append(text)
    return result


def _unique(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value).strip()
        if text and text not in result:
            result.append(text)
    return result
