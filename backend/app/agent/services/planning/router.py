from __future__ import annotations

from dataclasses import dataclass, field
import re
from time import perf_counter
from typing import Any

from app.agent.schemas.intent import (
    UnifiedIntent,
    UnifiedNextRoute,
    UnifiedPlanningDecision,
    UnifiedSearchTool,
    UnifiedShoppingIntent,
)
from app.agent.services.response.service import analyze_user_message
from app.agent.services.planning.rules import deterministic_decision
from app.modules.catalog.catalog_taxonomy import blocked_product_type_matches, resolve_product_type


RULE_DIRECT_THRESHOLD = 0.86
RULE_ASSIST_THRESHOLD = 0.65
LLM_TIMEOUT_MS = 2500
LLM_HARD_TIMEOUT_MS = 5000


@dataclass(slots=True)
class RuleScoreBreakdown:
    intent_score: float = 0.0
    product_type_score: float = 0.0
    taxonomy_score: float = 0.0
    slot_score: float = 0.0
    constraint_score: float = 0.0
    clarity_score: float = 0.0
    ambiguity_penalty: float = 0.0
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "intent_score": round(self.intent_score, 4),
            "product_type_score": round(self.product_type_score, 4),
            "taxonomy_score": round(self.taxonomy_score, 4),
            "slot_score": round(self.slot_score, 4),
            "constraint_score": round(self.constraint_score, 4),
            "clarity_score": round(self.clarity_score, 4),
            "ambiguity_penalty": round(self.ambiguity_penalty, 4),
            "confidence": round(self.confidence, 4),
        }


@dataclass(slots=True)
class RuleIntentResult:
    source: str
    confidence: float
    normalized_user_need: str
    decision: UnifiedPlanningDecision
    score_breakdown: RuleScoreBreakdown
    ambiguity_flags: list[str] = field(default_factory=list)
    requires_llm_reasons: list[str] = field(default_factory=list)
    conflict_logs: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        plan = self.decision.search_plan
        return {
            "source": self.source,
            "intent": self.decision.intent.value,
            "shopping_intent": self.decision.shopping_intent.value,
            "confidence": round(self.confidence, 4),
            "normalized_user_need": self.normalized_user_need,
            "category": plan.category,
            "subcategory": plan.subcategory,
            "core_product_type": plan.core_product_type,
            "core_product_aliases": plan.core_product_aliases,
            "brand": plan.brand,
            "min_price": plan.min_price,
            "max_price": plan.max_price,
            "preferences": plan.preferences,
            "excluded_terms": plan.excluded_terms,
            "hard_constraints": plan.hard_constraints,
            "soft_constraints": plan.soft_constraints,
            "negative_constraints": plan.negative_constraints,
            "non_relaxable_constraints": plan.non_relaxable_constraints,
            "relaxable_constraints": plan.relaxable_constraints,
            "taxonomy_path": plan.taxonomy_path,
            "blocked_product_types": plan.blocked_product_types,
            "allowed_product_type_aliases": plan.allowed_product_type_aliases,
            "query_expansion_terms": plan.query_expansion_terms,
            "recall_terms": plan.recall_terms,
            "retrieval_focus": plan.retrieval_focus,
            "recommendation_limit": plan.recommendation_limit,
            "ambiguity_flags": self.ambiguity_flags,
            "requires_llm_reasons": self.requires_llm_reasons,
            "score_breakdown": self.score_breakdown.to_dict(),
            "conflict_logs": self.conflict_logs,
        }


@dataclass(slots=True)
class HybridRouteDecision:
    route: str
    rule_confidence: float
    direct_threshold: float
    assist_threshold: float
    llm_called: bool = False
    llm_timeout: bool = False
    requires_llm_reasons: list[str] = field(default_factory=list)
    ambiguity_flags: list[str] = field(default_factory=list)
    conflicts: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "route": self.route,
            "rule_confidence": round(self.rule_confidence, 4),
            "direct_threshold": self.direct_threshold,
            "assist_threshold": self.assist_threshold,
            "llm_called": self.llm_called,
            "llm_timeout": self.llm_timeout,
            "requires_llm_reasons": self.requires_llm_reasons,
            "ambiguity_flags": self.ambiguity_flags,
            "conflicts": self.conflicts,
        }


@dataclass(slots=True)
class HybridRouterOutput:
    rule_result: RuleIntentResult
    route_decision: HybridRouteDecision
    timing: dict[str, Any]


def build_hybrid_router_output(
    *,
    message: str,
    previous_state: dict[str, Any] | None,
    direct_threshold: float = RULE_DIRECT_THRESHOLD,
    assist_threshold: float = RULE_ASSIST_THRESHOLD,
) -> HybridRouterOutput:
    started = perf_counter()
    parse_started = perf_counter()
    rule_result = parse_rule_intent(message=message, previous_state=previous_state or {})
    rule_parse_ms = _elapsed_ms(parse_started)

    route_started = perf_counter()
    route = choose_hybrid_route(
        rule_result=rule_result,
        direct_threshold=direct_threshold,
        assist_threshold=assist_threshold,
    )
    route_ms = _elapsed_ms(route_started)
    return HybridRouterOutput(
        rule_result=rule_result,
        route_decision=route,
        timing={
            "rule_parse_ms": rule_parse_ms,
            "confidence_score_ms": rule_result.score_breakdown.to_dict().get("_score_ms", 0.0),
            "route_decision_ms": route_ms,
            "llm_call_ms": 0.0,
            "arbitration_ms": 0.0,
            "total_ms": _elapsed_ms(started),
        },
    )


def parse_rule_intent(*, message: str, previous_state: dict[str, Any] | None) -> RuleIntentResult:
    previous_state = previous_state or {}
    decision = deterministic_decision(message=message, previous_state=previous_state)
    analysis = analyze_user_message(message, previous_state=previous_state)
    decision = _augment_rule_decision(decision, message=message, analysis=analysis)
    ambiguity_flags, requires_llm_reasons = _ambiguity_and_llm_reasons(decision, message, previous_state)
    score_breakdown = _score_rule_decision(
        decision=decision,
        message=message,
        ambiguity_flags=ambiguity_flags,
        requires_llm_reasons=requires_llm_reasons,
    )
    if decision.intent == UnifiedIntent.SHOPPING:
        decision = decision.model_copy(update={"confidence": max(decision.confidence, score_breakdown.confidence)})
    return RuleIntentResult(
        source="rule",
        confidence=score_breakdown.confidence,
        normalized_user_need=decision.normalized_user_need or decision.search_plan.query or message.strip(),
        decision=decision,
        score_breakdown=score_breakdown,
        ambiguity_flags=ambiguity_flags,
        requires_llm_reasons=requires_llm_reasons,
    )


def choose_hybrid_route(
    *,
    rule_result: RuleIntentResult,
    direct_threshold: float = RULE_DIRECT_THRESHOLD,
    assist_threshold: float = RULE_ASSIST_THRESHOLD,
) -> HybridRouteDecision:
    confidence = rule_result.confidence
    hard_llm_reasons = {
        "context_reference",
        "image_reference",
        "compare_intent",
        "cart_intent",
        "memory_intent",
    }
    requires_hard_llm = bool(hard_llm_reasons.intersection(rule_result.requires_llm_reasons))
    direct_allowed = (
        rule_result.decision.intent == UnifiedIntent.SHOPPING
        and rule_result.decision.shopping_intent == UnifiedShoppingIntent.RECOMMEND
        and rule_result.decision.execution_plan.next_route == UnifiedNextRoute.SHOPPING_TEXT
        and not rule_result.requires_llm_reasons
        and not rule_result.conflict_logs
    )
    if confidence >= direct_threshold and direct_allowed:
        route = "rule_direct"
    elif requires_hard_llm:
        route = "llm_primary"
    elif confidence >= assist_threshold and rule_result.decision.intent == UnifiedIntent.SHOPPING:
        route = "rule_assisted_llm"
    else:
        route = "llm_primary"
    return HybridRouteDecision(
        route=route,
        rule_confidence=confidence,
        direct_threshold=direct_threshold,
        assist_threshold=assist_threshold,
        requires_llm_reasons=rule_result.requires_llm_reasons,
        ambiguity_flags=rule_result.ambiguity_flags,
        conflicts=list(rule_result.conflict_logs),
    )


def arbitrate_planning_decision(
    *,
    rule_result: RuleIntentResult,
    llm_decision: UnifiedPlanningDecision,
    route_decision: HybridRouteDecision,
) -> tuple[UnifiedPlanningDecision, list[dict[str, Any]]]:
    if rule_result.decision.intent != UnifiedIntent.SHOPPING:
        return llm_decision, []

    rule_plan = rule_result.decision.search_plan
    llm_plan = llm_decision.search_plan
    conflicts: list[dict[str, Any]] = []
    update: dict[str, Any] = {}

    for key in ("min_price", "max_price", "brand"):
        rule_value = getattr(rule_plan, key)
        llm_value = getattr(llm_plan, key)
        if rule_value not in (None, "") and llm_value != rule_value:
            update[key] = rule_value
            conflicts.append({"type": f"{key}_preserved", "rule": rule_value, "llm": llm_value})

    if rule_plan.excluded_terms:
        merged = _unique([*rule_plan.excluded_terms, *llm_plan.excluded_terms])
        if merged != llm_plan.excluded_terms:
            update["excluded_terms"] = merged
            conflicts.append(
                {"type": "excluded_terms_union", "rule": rule_plan.excluded_terms, "llm": llm_plan.excluded_terms}
            )

    if rule_plan.negative_constraints:
        merged = _unique([*rule_plan.negative_constraints, *llm_plan.negative_constraints])
        if merged != llm_plan.negative_constraints:
            update["negative_constraints"] = merged

    product_score = rule_result.score_breakdown.product_type_score
    if rule_plan.core_product_type and (
        not llm_plan.core_product_type or llm_plan.core_product_type != rule_plan.core_product_type
    ):
        if product_score >= 0.9 or route_decision.route == "rule_assisted_llm":
            update.update(
                {
                    "core_product_type": rule_plan.core_product_type,
                    "core_product_aliases": rule_plan.core_product_aliases,
                    "must_match_product_type": rule_plan.must_match_product_type,
                    "taxonomy_path": rule_plan.taxonomy_path,
                    "blocked_product_types": rule_plan.blocked_product_types,
                    "allowed_product_type_aliases": rule_plan.allowed_product_type_aliases,
                    "category": rule_plan.category or llm_plan.category,
                    "subcategory": rule_plan.subcategory or llm_plan.subcategory,
                }
            )
            conflicts.append(
                {
                    "type": "core_product_type_preserved",
                    "rule": rule_plan.core_product_type,
                    "llm": llm_plan.core_product_type,
                }
            )

    for key in (
        "hard_constraints",
        "non_relaxable_constraints",
        "preferences",
        "soft_constraints",
        "relaxable_constraints",
        "boost_terms",
        "retrieval_focus",
        "query_expansion_terms",
        "recall_terms",
    ):
        rule_values = list(getattr(rule_plan, key) or [])
        llm_values = list(getattr(llm_plan, key) or [])
        if rule_values:
            update[key] = _unique([*rule_values, *llm_values])

    if rule_plan.query and not llm_plan.query:
        update["query"] = rule_plan.query
    if rule_plan.question_type and not llm_plan.question_type:
        update["question_type"] = rule_plan.question_type

    if not update:
        return llm_decision, conflicts

    merged_plan = llm_plan.model_copy(update=update)
    decision_update: dict[str, Any] = {"search_plan": merged_plan}
    if route_decision.route == "rule_assisted_llm":
        decision_update["confidence"] = max(llm_decision.confidence, rule_result.confidence)
        if llm_decision.intent != UnifiedIntent.SHOPPING:
            decision_update["intent"] = UnifiedIntent.SHOPPING
            decision_update["shopping_intent"] = UnifiedShoppingIntent.RECOMMEND
            decision_update["execution_plan"] = rule_result.decision.execution_plan
    return llm_decision.model_copy(update=decision_update), conflicts


def _augment_rule_decision(
    decision: UnifiedPlanningDecision,
    *,
    message: str,
    analysis: dict[str, Any],
) -> UnifiedPlanningDecision:
    if decision.intent != UnifiedIntent.SHOPPING:
        return decision
    plan = decision.search_plan
    preferences = _normalize_preferences(
        _unique([*plan.preferences, *_extract_rule_preferences(message), *_string_list(analysis.get("preferences"))])
    )
    excluded_terms = _unique([*plan.excluded_terms, *_string_list(analysis.get("excluded_terms"))])
    product_type = resolve_product_type(
        plan.core_product_type,
        plan.subcategory,
        plan.category,
        plan.query,
        message,
        preferences,
    )
    category = plan.category or product_type.get("category")
    subcategory = plan.subcategory or product_type.get("subcategory")
    core_product_type = plan.core_product_type or product_type.get("core_product_type")
    core_aliases = _unique([*plan.core_product_aliases, *(product_type.get("core_product_aliases") or [])])
    taxonomy_path = _unique([*plan.taxonomy_path, *(product_type.get("taxonomy_path") or [])])
    blocked = _unique([*plan.blocked_product_types, *(product_type.get("blocked_product_types") or [])])
    allowed_aliases = _unique(
        [*plan.allowed_product_type_aliases, *(product_type.get("allowed_product_type_aliases") or core_aliases)]
    )
    query_expansion_terms = _unique(
        [
            *plan.query_expansion_terms,
            *_specific_expansion_terms(core_product_type, preferences, message),
        ]
    )
    recall_terms = _unique(
        [*plan.recall_terms, plan.query, category or "", subcategory or "", core_product_type or "", *preferences]
    )
    retrieval_focus = _unique([*plan.retrieval_focus, *preferences, core_product_type or ""])
    hard_constraints = _unique(
        [
            *plan.hard_constraints,
            *_hard_constraint_labels(plan, core_product_type, category, subcategory, excluded_terms),
        ]
    )
    negative_constraints = _unique([*plan.negative_constraints, *[f"exclude:{term}" for term in excluded_terms]])
    soft_constraints = _unique([*plan.soft_constraints, *preferences])
    non_relaxable = _unique([*plan.non_relaxable_constraints, *hard_constraints, *negative_constraints])
    relaxable = _unique([*plan.relaxable_constraints, *soft_constraints])
    attributes = dict(plan.attributes or {})
    if "油皮" in preferences:
        attributes.setdefault("skin_type", "油皮")
    if "敏感肌" in preferences:
        attributes.setdefault("skin_type", "敏感肌")

    plan = plan.model_copy(
        update={
            "category": category,
            "raw_category": plan.raw_category or category,
            "subcategory": subcategory,
            "preferences": preferences,
            "excluded_terms": excluded_terms,
            "boost_terms": _normalize_preferences(_unique([*plan.boost_terms, *preferences])),
            "query_expansion_terms": query_expansion_terms,
            "recall_terms": recall_terms,
            "retrieval_focus": retrieval_focus,
            "core_product_type": core_product_type,
            "core_product_aliases": core_aliases,
            "must_match_product_type": bool(plan.must_match_product_type or core_product_type),
            "taxonomy_path": taxonomy_path,
            "blocked_product_types": blocked,
            "allowed_product_type_aliases": allowed_aliases,
            "attributes": attributes,
            "hard_constraints": hard_constraints,
            "soft_constraints": soft_constraints,
            "negative_constraints": negative_constraints,
            "relaxable_constraints": relaxable,
            "non_relaxable_constraints": non_relaxable,
        }
    )
    return decision.model_copy(update={"search_plan": plan})


def _score_rule_decision(
    *,
    decision: UnifiedPlanningDecision,
    message: str,
    ambiguity_flags: list[str],
    requires_llm_reasons: list[str],
) -> RuleScoreBreakdown:
    plan = decision.search_plan
    intent_score = _intent_score(message, decision)
    product_type_score = _product_type_score(message, plan.core_product_type, plan.core_product_aliases)
    taxonomy_score = 1.0 if plan.category and plan.subcategory else 0.6 if plan.category else 0.0
    extracted_slot_count = sum(
        [
            plan.min_price is not None or plan.max_price is not None,
            bool(plan.brand),
            bool(plan.excluded_terms),
            bool(plan.preferences),
            bool(plan.attributes),
        ]
    )
    expected_slot_count = 3 if plan.category == "美妆护肤" else 2
    slot_score = min(extracted_slot_count / expected_slot_count, 1.0)
    constraint_score = 0.0
    if plan.core_product_type:
        constraint_score += 0.35
    if plan.max_price is not None or plan.min_price is not None:
        constraint_score += 0.20
    if plan.excluded_terms:
        constraint_score += 0.20
    if plan.preferences:
        constraint_score += 0.15
    if plan.hard_constraints and plan.non_relaxable_constraints:
        constraint_score += 0.10
    constraint_score = min(constraint_score, 1.0)
    clarity_score = 1.0 if not ambiguity_flags else 0.7 if len(ambiguity_flags) <= 1 else 0.4
    ambiguity_penalty = 0.0
    if "context_reference" in requires_llm_reasons:
        ambiguity_penalty += 0.25
    if "image_reference" in requires_llm_reasons:
        ambiguity_penalty += 0.30
    if "product_type_conflict" in ambiguity_flags:
        ambiguity_penalty += 0.25
    if "multi_intent" in ambiguity_flags:
        ambiguity_penalty += 0.20
    if "vague_preference" in requires_llm_reasons:
        ambiguity_penalty += 0.15
    confidence = (
        0.20 * intent_score
        + 0.25 * product_type_score
        + 0.15 * taxonomy_score
        + 0.15 * slot_score
        + 0.15 * constraint_score
        + 0.10 * clarity_score
        - ambiguity_penalty
    )
    return RuleScoreBreakdown(
        intent_score=intent_score,
        product_type_score=product_type_score,
        taxonomy_score=taxonomy_score,
        slot_score=slot_score,
        constraint_score=constraint_score,
        clarity_score=clarity_score,
        ambiguity_penalty=ambiguity_penalty,
        confidence=max(0.0, min(confidence, 1.0)),
    )


def _ambiguity_and_llm_reasons(
    decision: UnifiedPlanningDecision,
    message: str,
    previous_state: dict[str, Any],
) -> tuple[list[str], list[str]]:
    ambiguity_flags: list[str] = []
    reasons: list[str] = []
    text = message.replace(" ", "")
    if _has_context_reference(text):
        reasons.append("context_reference")
        ambiguity_flags.append("context_reference")
    if _has_image_reference(text) or previous_state.get("has_image_attachment"):
        reasons.append("image_reference")
    if decision.intent == UnifiedIntent.COMPARE:
        reasons.append("compare_intent")
    if decision.intent == UnifiedIntent.CART:
        reasons.append("cart_intent")
    if decision.intent == UnifiedIntent.MEMORY:
        reasons.append("memory_intent")
    if _is_multi_intent(text):
        ambiguity_flags.append("multi_intent")
        reasons.append("multi_intent")
    if decision.intent == UnifiedIntent.SHOPPING and not decision.search_plan.core_product_type:
        reasons.append("product_type_missing")
    if _is_vague_preference_only(text, decision):
        reasons.append("vague_preference")
        ambiguity_flags.append("vague_preference")
    blocked = blocked_product_type_matches(
        {
            "blocked_product_types": decision.search_plan.blocked_product_types,
        },
        message,
    )
    if blocked:
        ambiguity_flags.append("product_type_conflict")
    return _unique(ambiguity_flags), _unique(reasons)


def _intent_score(message: str, decision: UnifiedPlanningDecision) -> float:
    if decision.intent == UnifiedIntent.SHOPPING and any(
        word in message for word in ["推荐", "想买", "买", "选", "挑", "有没有", "适合", "预算", "能用"]
    ):
        return 1.0
    if decision.intent == UnifiedIntent.SHOPPING and decision.search_plan.core_product_type:
        return 0.7
    if decision.intent in {UnifiedIntent.CART, UnifiedIntent.COMPARE, UnifiedIntent.MEMORY}:
        return 0.8
    if decision.intent in {UnifiedIntent.STATIC_RESPONSE, UnifiedIntent.OUT_OF_SCOPE}:
        return 0.6
    return 0.3


def _product_type_score(message: str, core_product_type: str | None, aliases: list[str]) -> float:
    if not core_product_type:
        return 0.0
    if core_product_type in message:
        return 1.0
    if any(alias and alias in message for alias in aliases):
        return 0.9
    return 0.5


def _extract_rule_preferences(message: str) -> list[str]:
    mapping = {
        "抗皱": ["抗皱", "不容易皱", "不易皱", "免烫"],
        "控油": ["控油"],
        "清爽": ["清爽", "不油", "不要太油", "不油腻"],
        "温和": ["温和"],
        "低刺激": ["低刺激", "不刺激"],
        "修护": ["修护", "修复"],
        "屏障": ["屏障"],
        "日常用": ["日常用", "日常"],
        "拍照好": ["拍照好", "拍照强", "拍照"],
        "通勤": ["通勤"],
        "敏感肌": ["敏感肌"],
        "保湿": ["保湿"],
        "轻薄": ["轻薄"],
        "透气": ["透气"],
    }
    result: list[str] = []
    for label, triggers in mapping.items():
        if any(trigger in message for trigger in triggers):
            result.append(label)
    return _unique(result)


def _normalize_preferences(values: list[str]) -> list[str]:
    normalized = _unique(values)
    if "拍照好" in normalized and "拍照" in normalized:
        normalized = [value for value in normalized if value != "拍照"]
    if "抗皱" in normalized:
        normalized = [value for value in normalized if value not in {"不容易皱", "不易皱"}]
    return normalized


def _specific_expansion_terms(core_product_type: str | None, preferences: list[str], message: str) -> list[str]:
    terms: list[str] = []
    prefs = set(preferences)
    if core_product_type == "衬衫":
        if prefs.intersection({"抗皱", "通勤"}):
            terms.extend(["免烫衬衫", "通勤衬衫"])
    elif core_product_type == "洗面奶":
        if prefs.intersection({"控油", "清爽", "油皮"}):
            terms.extend(["控油洁面", "清爽洁面", "油皮洗面奶"])
    elif core_product_type == "面霜":
        if prefs.intersection({"敏感肌", "温和", "低刺激", "修护", "屏障"}) or "敏感肌" in message:
            terms.extend(["温和", "低刺激", "修护", "屏障"])
        if "保湿" in prefs:
            terms.append("保湿面霜")
    elif core_product_type == "防晒":
        if prefs.intersection({"清爽", "轻薄"}):
            terms.extend(["清爽防晒", "轻薄防晒"])
    elif core_product_type == "手机":
        if prefs.intersection({"拍照好", "日常用"}):
            terms.extend(["拍照手机", "日常用手机"])
    return _unique(terms)


def _hard_constraint_labels(
    plan: Any,
    core_product_type: str | None,
    category: str | None,
    subcategory: str | None,
    excluded_terms: list[str],
) -> list[str]:
    labels: list[str] = []
    if category:
        labels.append(f"category:{category}")
    if subcategory:
        labels.append(f"subcategory:{subcategory}")
    if core_product_type:
        labels.append(f"core_product_type:{core_product_type}")
    if plan.min_price is not None:
        labels.append(f"min_price={plan.min_price}")
    if plan.max_price is not None:
        labels.append(f"max_price={plan.max_price}")
    if plan.brand:
        labels.append(f"brand:{plan.brand}")
    labels.extend([f"exclude:{term}" for term in excluded_terms])
    return labels


def _has_context_reference(text: str) -> bool:
    return any(word in text for word in ["这个", "这款", "上一款", "上一个", "刚才", "之前", "我之前", "前面"])


def _has_image_reference(text: str) -> bool:
    return any(word in text for word in ["图片", "图里", "照片", "同款", "这张图"])


def _is_multi_intent(text: str) -> bool:
    shopping = any(word in text for word in ["推荐", "想买", "买", "选", "挑"])
    compare = any(word in text for word in ["对比", "比较", "哪个好", "区别"])
    cart = any(word in text for word in ["购物车", "加购", "加入购物车"])
    return sum([shopping, compare, cart]) >= 2


def _is_vague_preference_only(text: str, decision: UnifiedPlanningDecision) -> bool:
    vague = any(word in text for word in ["高级", "别太贵", "不踩雷", "适合我", "送女朋友", "送男朋友", "有质感"])
    return vague and not decision.search_plan.core_product_type


def _string_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return _unique([str(item).strip() for item in value if str(item or "").strip()])
    if value in (None, ""):
        return []
    return [str(value).strip()]


def _unique(values: list[Any]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if text and text not in result:
            result.append(text)
    return result


def _elapsed_ms(started_at: float) -> float:
    return round((perf_counter() - started_at) * 1000, 2)
