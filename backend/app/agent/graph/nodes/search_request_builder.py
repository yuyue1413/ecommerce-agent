from __future__ import annotations

from collections.abc import AsyncIterator
from decimal import Decimal, InvalidOperation
from time import perf_counter
from typing import Any

from pydantic import ValidationError

from app.agent.graph.nodes.base import BaseNode
from app.agent.graph.nodes.guard_helpers import (
    image_refs_from_state as _image_refs_from_state,
    merge_dicts as _merge_dicts,
    split_search_attributes as _split_search_attributes,
    valid_external_image_refs as _valid_external_image_refs,
)
from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext, ToolRequest
from app.agent.services.multimodal.visual_taxonomy import build_same_product_visual_query, normalize_text_taxonomy
from app.agent.services.recommendation.limits import resolve_recommendation_limit, search_limit_for_display
from app.agent.tools.catalog import SearchProductsInput
from app.modules.catalog.catalog_taxonomy import normalize_category, product_type_by_id, resolve_product_type


class SearchRequestBuilderNode(BaseNode):
    trace_step = "search_request_builder"
    status_stage = "search_request_builder"
    status_text = "正在生成商品检索请求..."

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        started_at = perf_counter()
        state.tool_requests = []
        state.guard_block_reason = None
        builder_output = build_search_request(state)
        if builder_output.get("error"):
            state.guard_block_reason = str(builder_output["error"])
        else:
            tool_args = builder_output["tool_args"]
            guard_error = guard_check_search_request(context, state, tool_args)
            if guard_error:
                state.guard_block_reason = guard_error
            else:
                state.effective_constraints = builder_output.get("standard_constraints") or tool_args
                state.search_rewrite = {
                    **(state.search_rewrite or {}),
                    "search_query": tool_args.get("query"),
                    "query": tool_args.get("query"),
                    "category": tool_args.get("category"),
                    "subcategory": tool_args.get("subcategory"),
                    "brand": tool_args.get("brand"),
                    "min_price": tool_args.get("min_price"),
                    "max_price": tool_args.get("max_price"),
                    "excluded_terms": tool_args.get("excluded_terms") or [],
                    "query_expansion_terms": tool_args.get("query_expansion_terms") or [],
                    "recall_terms": tool_args.get("recall_terms") or [],
                    "boost_terms": tool_args.get("boost_terms") or [],
                    "image_refs": tool_args.get("image_refs") or [],
                    "image_intent": tool_args.get("image_intent"),
                    "visual_terms": tool_args.get("visual_terms") or [],
                    "visual_attributes": tool_args.get("visual_attributes") or {},
                    "visual_soft_attributes": tool_args.get("visual_soft_attributes") or {},
                    "ranking_hints": tool_args.get("ranking_hints") or [],
                    "question_type": tool_args.get("question_type") or "recommendation",
                    "retrieval_focus": tool_args.get("retrieval_focus") or [],
                    "recommendation_limit": builder_output.get("recommendation_limit"),
                }
                state.analysis["effective_constraints"] = state.effective_constraints
                state.analysis["search_rewrite"] = state.search_rewrite
                state.current_state["effective_constraints"] = state.effective_constraints
                state.current_state["last_search_rewrite"] = state.search_rewrite
                state.tool_requests.append(ToolRequest(name="search_products", args=tool_args))

        state.current_state["search_request_builder"] = builder_output
        if builder_output.get("source_map"):
            state.current_state["search_arg_source_map"] = builder_output["source_map"]

        await context.record_trace(
            trace_id=state.trace_id,
            session_id=state.session_id,
            user_id=state.chat_user_id,
            step_name=self.trace_step,
            status="blocked" if state.guard_block_reason else "success",
            latency_ms=round((perf_counter() - started_at) * 1000),
            tool_args={
                "input_summary": "从 UnifiedPlanning.search_plan 生成 search_products 参数",
                "decision": {
                    "source": "unified_planning",
                    "rule_expansion": False,
                    "blocked_reason": state.guard_block_reason,
                },
                "search_constraints": _trace_search_args(builder_output.get("tool_args") or {}),
                "source_map": builder_output.get("source_map") or {},
            },
            observation_summary=(
                f"query={(builder_output.get('tool_args') or {}).get('query') or ''} "
                f"blocked={state.guard_block_reason or 'no'}"
            ),
        )
        if False:
            yield AgentOutputEvent("noop")


def build_search_request(state: AgentGraphState) -> dict[str, Any]:
    planning = state.current_state.get("unified_planning") if isinstance(state.current_state, dict) else {}
    planning_search_plan = planning.get("search_plan") if isinstance(planning, dict) else None
    execution = planning.get("execution_plan") if isinstance(planning, dict) else {}
    analysis_execution = (
        state.analysis.get("execution_plan") if isinstance(state.analysis.get("execution_plan"), dict) else {}
    )
    execution = {**(analysis_execution or {}), **(execution or {})}
    next_route = str((execution or {}).get("next_route") or "").strip()
    if not isinstance(planning_search_plan, dict) and not isinstance(state.effective_constraints, dict):
        return {"error": "missing_unified_search_plan"}
    if next_route not in {"shopping_text", "shopping_image", "compare"} and state.action not in {"shopping", "compare"}:
        return {"error": "unsupported_builder_route"}

    rewrite = state.search_rewrite or state.analysis.get("search_rewrite") or {}
    search_plan = _merge_search_plan_sources(
        planning_search_plan if isinstance(planning_search_plan, dict) else {},
        rewrite if isinstance(rewrite, dict) else {},
        state.effective_constraints if isinstance(state.effective_constraints, dict) else {},
    )
    search_plan = normalize_text_taxonomy(search_plan, message=state.request.message)
    raw_image_refs = _image_refs_from_state(state, analysis=state.analysis, rewrite=rewrite, search_args=search_plan)
    image_refs = _valid_external_image_refs(raw_image_refs)
    image_intent = _blank(
        search_plan.get("image_intent")
        or rewrite.get("image_intent")
        or state.analysis.get("image_intent")
        or (execution or {}).get("image_intent")
    )
    if image_intent == "none":
        image_intent = None
    visual_terms = _unique(
        [
            *(state.analysis.get("visual_terms") or []),
            *(rewrite.get("visual_terms") or []),
            *(search_plan.get("visual_terms") or []),
        ]
    )[:16]
    visual_attributes = _merge_dicts(
        state.analysis.get("visual_attributes"),
        rewrite.get("visual_attributes"),
        search_plan.get("visual_attributes"),
    )
    visual_soft_attributes = _merge_dicts(
        search_plan.get("visual_soft_attributes"),
        state.analysis.get("visual_soft_attributes"),
        rewrite.get("visual_soft_attributes"),
        search_plan.get("soft_attributes"),
    )
    search_plan["image_refs"] = image_refs
    search_plan["image_intent"] = image_intent
    search_plan["visual_terms"] = visual_terms
    search_plan["visual_attributes"] = visual_attributes
    if visual_soft_attributes:
        search_plan["visual_soft_attributes"] = visual_soft_attributes
        search_plan["soft_attributes"] = {**(search_plan.get("soft_attributes") or {}), **visual_soft_attributes}

    visual_taxonomy_inferred = isinstance(search_plan.get("visual_category_infer"), dict)
    normalized = _normalize_search_plan(
        search_plan,
        fallback_query=state.analysis.get("query") or state.request.message,
        visual_taxonomy_inferred=visual_taxonomy_inferred,
        user_message=state.request.message,
    )
    normalized["image_refs"] = image_refs
    normalized["image_intent"] = image_intent
    normalized["visual_terms"] = visual_terms
    normalized["visual_attributes"] = visual_attributes
    normalized["visual_soft_attributes"] = visual_soft_attributes
    normalized = _split_search_attributes(normalized, image_intent=image_intent)
    soft_attribute_terms = _soft_attribute_terms(normalized.get("soft_attributes") or {})
    visual_recall_terms = _visual_recall_terms(visual_terms, visual_attributes, visual_soft_attributes)
    normalized["boost_terms"] = _remove_excluded(
        _unique([*(normalized.get("boost_terms") or []), *soft_attribute_terms, *visual_recall_terms]),
        normalized.get("excluded_terms") or [],
    )[:24]
    normalized["query_expansion_terms"] = _remove_excluded(
        _unique([*(normalized.get("query_expansion_terms") or []), *soft_attribute_terms, *visual_recall_terms]),
        normalized.get("excluded_terms") or [],
    )[:24]
    normalized["soft_constraints"] = _remove_excluded(
        _unique([*(normalized.get("soft_constraints") or []), *soft_attribute_terms, *visual_recall_terms]),
        normalized.get("excluded_terms") or [],
    )[:24]
    normalized["ranking_hints"] = _unique(
        [*(search_plan.get("ranking_hints") or []), *soft_attribute_terms, *visual_recall_terms]
    )[:24]
    if image_intent == "same_product":
        normalized["query"] = build_same_product_visual_query(
            query=normalized.get("query") or "图片同款",
            category=normalized.get("category"),
            subcategory=normalized.get("subcategory"),
            visual_terms=visual_terms,
            boost_terms=normalized.get("boost_terms") or [],
        )
    display_limit = resolve_recommendation_limit(
        normalized.get("recommendation_limit"),
        state.analysis.get("recommendation_limit"),
        state.current_state.get("recommendation_limit"),
    )
    search_limit = search_limit_for_display(display_limit)
    source_map = _source_map(search_plan)
    source_map.setdefault("limit", "runtime_default")

    tool_args = {
        "query": normalized["query"],
        "category": normalized.get("category"),
        "subcategory": normalized.get("subcategory"),
        "min_price": normalized.get("min_price"),
        "max_price": normalized.get("max_price"),
        "brand": normalized.get("brand"),
        "attributes": normalized.get("attributes") or {},
        "excluded_terms": normalized.get("excluded_terms") or [],
        "query_expansion_terms": normalized.get("query_expansion_terms") or [],
        "recall_terms": normalized.get("recall_terms") or [],
        "image_refs": normalized.get("image_refs") or [],
        "image_intent": normalized.get("image_intent"),
        "visual_terms": normalized.get("visual_terms") or [],
        "visual_attributes": normalized.get("visual_attributes") or {},
        "visual_soft_attributes": normalized.get("visual_soft_attributes") or {},
        "boost_terms": normalized.get("boost_terms") or [],
        "ranking_hints": normalized.get("ranking_hints") or [],
        "question_type": normalized.get("question_type") or "recommendation",
        "retrieval_focus": normalized.get("retrieval_focus") or [],
        "core_product_type": normalized.get("core_product_type"),
        "core_product_aliases": normalized.get("core_product_aliases") or [],
        "must_match_product_type": bool(normalized.get("must_match_product_type")),
        "taxonomy_path": normalized.get("taxonomy_path") or [],
        "blocked_product_types": normalized.get("blocked_product_types") or [],
        "allowed_product_type_aliases": normalized.get("allowed_product_type_aliases") or [],
        "hard_constraints": normalized.get("hard_constraints") or [],
        "soft_constraints": normalized.get("soft_constraints") or [],
        "negative_constraints": normalized.get("negative_constraints") or [],
        "inferred_constraints": normalized.get("inferred_constraints") or [],
        "relaxable_constraints": normalized.get("relaxable_constraints") or [],
        "non_relaxable_constraints": normalized.get("non_relaxable_constraints") or [],
        "limit": search_limit,
    }
    try:
        validated = SearchProductsInput.model_validate(tool_args)
    except ValidationError as exc:
        return {"error": "invalid_search_products_input", "validation_error": exc.errors()}
    tool_args = validated.model_dump(mode="python")
    tool_args["min_price"] = _number_or_none(tool_args.get("min_price"))
    tool_args["max_price"] = _number_or_none(tool_args.get("max_price"))
    return {
        "tool_args": _compact_tool_args(tool_args),
        "source_map": source_map,
        "recommendation_limit": display_limit,
        "standard_constraints": {
            **_compact_tool_args(tool_args),
            "raw_category": normalized.get("raw_category"),
            "preferences": normalized.get("preferences") or [],
            "soft_attributes": normalized.get("soft_attributes") or {},
            "attribute_sources": normalized.get("attribute_sources") or {},
            "search_arg_source_map": source_map,
            "recommendation_limit": display_limit,
            "search_limit": search_limit,
            "rule_expansion_applied": False,
        },
    }


def guard_check_search_request(context: GraphContext, state: AgentGraphState, tool_args: dict[str, Any]) -> str | None:
    if "search_products" not in set(state.allowed_tools or []):
        return "search_tool_not_allowed"
    if not context.registry.has("search_products"):
        return "search_tool_unavailable"
    try:
        SearchProductsInput.model_validate(tool_args)
    except ValidationError:
        return "invalid_search_products_input"
    if tool_args.get("image_intent") not in (None, "", "none") and not tool_args.get("image_refs"):
        return "image_unavailable"
    return None


def _normalize_search_plan(
    search_plan: dict[str, Any],
    *,
    fallback_query: str,
    visual_taxonomy_inferred: bool = False,
    user_message: str = "",
) -> dict[str, Any]:
    query = str(search_plan.get("query") or fallback_query or "").strip()
    raw_category = _blank(search_plan.get("raw_category"))
    subcategory = _blank(search_plan.get("subcategory"))
    category = normalize_category(
        _blank(search_plan.get("category")), raw_category=raw_category, subcategory=subcategory
    )
    excluded_terms = _unique(search_plan.get("excluded_terms") or [])
    preferences = _unique(search_plan.get("preferences") or [])
    boost_terms = _remove_excluded(_unique(search_plan.get("boost_terms") or preferences), excluded_terms)
    recall_terms = _remove_excluded(_unique(search_plan.get("recall_terms") or []), excluded_terms)
    expansion_terms = _remove_excluded(_unique(search_plan.get("query_expansion_terms") or []), excluded_terms)
    retrieval_focus = _remove_excluded(_unique(search_plan.get("retrieval_focus") or []), excluded_terms)
    product_type = _resolve_product_type(search_plan, query, raw_category, subcategory, preferences, recall_terms)
    if product_type:
        category = category or product_type.get("category")
        subcategory = subcategory or product_type.get("subcategory")
    if category:
        category = normalize_category(category, raw_category=raw_category, subcategory=subcategory)
    if subcategory and not category:
        inferred_category = normalize_category(None, raw_category=raw_category, subcategory=subcategory)
        if inferred_category:
            category = inferred_category
    hard_constraints = _unique(
        [*(search_plan.get("hard_constraints") or []), *_hard_constraint_labels(search_plan, category, subcategory)]
    )
    negative_constraints = _unique(
        [*(search_plan.get("negative_constraints") or []), *[f"exclude:{term}" for term in excluded_terms]]
    )
    soft_constraints = _remove_excluded(
        _unique([*(search_plan.get("soft_constraints") or []), *preferences, *boost_terms]), excluded_terms
    )
    core_product_type = product_type.get("core_product_type") or _blank(search_plan.get("core_product_type"))
    core_aliases = _unique(
        [*(search_plan.get("core_product_aliases") or []), *(product_type.get("core_product_aliases") or [])]
    )
    taxonomy_path = _unique([*(search_plan.get("taxonomy_path") or []), *(product_type.get("taxonomy_path") or [])])
    blocked_product_types = _unique(
        [*(search_plan.get("blocked_product_types") or []), *(product_type.get("blocked_product_types") or [])]
    )
    allowed_aliases = _unique(
        [
            *(search_plan.get("allowed_product_type_aliases") or []),
            *(product_type.get("allowed_product_type_aliases") or core_aliases),
        ]
    )
    hard_core_product_type = bool(core_product_type) and (
        not visual_taxonomy_inferred
        or bool(search_plan.get("must_match_product_type"))
        or _message_mentions_any(user_message, core_aliases or [core_product_type])
    )
    if hard_core_product_type:
        hard_constraints = _unique([*hard_constraints, f"core_product_type:{core_product_type}"])
    inferred_constraints = _unique(
        [
            *(search_plan.get("inferred_constraints") or []),
            *([f"taxonomy_path:{'/'.join(taxonomy_path)}"] if taxonomy_path else []),
        ]
    )
    relaxable_constraints = _unique([*(search_plan.get("relaxable_constraints") or []), *soft_constraints])
    non_relaxable_constraints = _unique(
        [
            *(search_plan.get("non_relaxable_constraints") or []),
            *hard_constraints,
            *negative_constraints,
            *([f"core_product_type:{core_product_type}"] if hard_core_product_type else []),
        ]
    )
    return {
        "query": query,
        "raw_category": raw_category,
        "category": category,
        "subcategory": subcategory,
        "brand": _blank(search_plan.get("brand")),
        "min_price": _decimal_or_none(search_plan.get("min_price")),
        "max_price": _decimal_or_none(search_plan.get("max_price")),
        "preferences": preferences,
        "excluded_terms": excluded_terms,
        "boost_terms": boost_terms,
        "query_expansion_terms": expansion_terms,
        "recall_terms": recall_terms,
        "retrieval_focus": retrieval_focus,
        "question_type": _blank(search_plan.get("question_type")) or "recommendation",
        "core_product_type": core_product_type,
        "core_product_aliases": core_aliases,
        "must_match_product_type": hard_core_product_type,
        "taxonomy_path": taxonomy_path,
        "blocked_product_types": blocked_product_types,
        "allowed_product_type_aliases": allowed_aliases,
        "attributes": search_plan.get("attributes") if isinstance(search_plan.get("attributes"), dict) else {},
        "soft_attributes": search_plan.get("soft_attributes")
        if isinstance(search_plan.get("soft_attributes"), dict)
        else {},
        "visual_soft_attributes": search_plan.get("visual_soft_attributes")
        if isinstance(search_plan.get("visual_soft_attributes"), dict)
        else {},
        "attribute_sources": search_plan.get("attribute_sources")
        if isinstance(search_plan.get("attribute_sources"), dict)
        else {},
        "hard_constraints": hard_constraints,
        "soft_constraints": soft_constraints,
        "negative_constraints": negative_constraints,
        "inferred_constraints": inferred_constraints,
        "relaxable_constraints": relaxable_constraints,
        "non_relaxable_constraints": non_relaxable_constraints,
        "recommendation_limit": _int_or_default(search_plan.get("recommendation_limit"), 3),
    }


def _merge_search_plan_sources(*sources: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for source in sources:
        if not isinstance(source, dict):
            continue
        for key, value in source.items():
            if value in (None, "", [], {}):
                continue
            if key in {
                "preferences",
                "excluded_terms",
                "boost_terms",
                "query_expansion_terms",
                "recall_terms",
                "retrieval_focus",
                "hard_constraints",
                "soft_constraints",
                "negative_constraints",
                "core_product_aliases",
                "taxonomy_path",
                "blocked_product_types",
                "allowed_product_type_aliases",
                "inferred_constraints",
                "relaxable_constraints",
                "non_relaxable_constraints",
                "visual_terms",
                "ranking_hints",
            }:
                result[key] = _unique([*(result.get(key) or []), *(value or [])])
            elif key in {
                "attributes",
                "soft_attributes",
                "visual_attributes",
                "visual_soft_attributes",
                "attribute_sources",
            }:
                current = result.get(key) if isinstance(result.get(key), dict) else {}
                result[key] = {**current, **(value if isinstance(value, dict) else {})}
            else:
                result[key] = value
    return result


def _resolve_product_type(
    search_plan: dict[str, Any],
    query: str,
    raw_category: str | None,
    subcategory: str | None,
    preferences: list[str],
    recall_terms: list[str],
) -> dict[str, Any]:
    configured = product_type_by_id(search_plan.get("core_product_type"))
    if configured:
        return configured
    return resolve_product_type(
        query,
        raw_category,
        search_plan.get("category"),
        subcategory,
        preferences,
        recall_terms,
    )


def _hard_constraint_labels(search_plan: dict[str, Any], category: str | None, subcategory: str | None) -> list[str]:
    labels: list[str] = []
    if category:
        labels.append(f"category:{category}")
    if subcategory:
        labels.append(f"subcategory:{subcategory}")
    if search_plan.get("brand"):
        labels.append(f"brand:{search_plan.get('brand')}")
    if search_plan.get("min_price") is not None:
        labels.append(f"min_price={search_plan.get('min_price')}")
    if search_plan.get("max_price") is not None:
        labels.append(f"max_price={search_plan.get('max_price')}")
    for term in search_plan.get("excluded_terms") or []:
        text = str(term or "").strip()
        if text:
            labels.append(f"exclude:{text}")
    return labels


def _source_map(search_plan: dict[str, Any]) -> dict[str, str]:
    result: dict[str, str] = {}
    for key, value in search_plan.items():
        if value not in (None, "", [], {}):
            result[str(key)] = "unified_planning"
    for key in (
        "category",
        "hard_constraints",
        "soft_constraints",
        "negative_constraints",
        "core_product_type",
        "core_product_aliases",
        "must_match_product_type",
        "taxonomy_path",
        "blocked_product_types",
        "allowed_product_type_aliases",
        "inferred_constraints",
        "relaxable_constraints",
        "non_relaxable_constraints",
        "image_refs",
        "image_intent",
        "visual_terms",
        "visual_attributes",
        "visual_soft_attributes",
        "ranking_hints",
    ):
        result.setdefault(key, "search_request_builder")
    return result


def _trace_search_args(args: dict[str, Any]) -> dict[str, Any]:
    return _compact_tool_args(args)


def _compact_tool_args(args: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in args.items() if value not in (None, "", [], {})}


def _remove_excluded(values: list[str], excluded_terms: list[str]) -> list[str]:
    if not excluded_terms:
        return values
    result: list[str] = []
    for value in values:
        if any(term and (term in value or value in term) for term in excluded_terms):
            continue
        result.append(value)
    return _unique(result)


def _visual_recall_terms(
    visual_terms: list[str],
    visual_attributes: dict[str, Any],
    visual_soft_attributes: dict[str, Any],
) -> list[str]:
    values: list[Any] = [*visual_terms]
    for data in (visual_attributes, visual_soft_attributes):
        for value in (data or {}).values():
            if isinstance(value, list):
                values.extend(value)
            else:
                values.append(value)
    return _unique(values)[:16]


def _soft_attribute_terms(soft_attributes: dict[str, Any]) -> list[str]:
    terms: list[Any] = []
    for key, value in (soft_attributes or {}).items():
        values = value if isinstance(value, list) else [value]
        for item in values:
            text = str(item or "").strip()
            if not text:
                continue
            aliases = {
                "pump_bottle": ["泵头瓶", "按压泵"],
                "dropper_bottle": ["滴管瓶", "滴管设计"],
                "amber_brown": ["琥珀色瓶身", "棕色瓶身"],
                "black_gradient": ["黑色渐变瓶身", "黑色瓶身"],
                "silver": ["银色", "金属色"],
                "gold": ["金色"],
                "cylindrical": ["圆柱形", "圆柱瓶身"],
                "square_or_rectangular": ["方形瓶身", "矩形瓶身"],
                "transparent": ["透明"],
            }.get(text)
            terms.extend(aliases or [text])
    return _unique(terms)[:24]


def _message_mentions_any(message: str, terms: list[str]) -> bool:
    text = str(message or "")
    return any(term and term in text for term in terms)


def _unique(values: Any) -> list[str]:
    result: list[str] = []
    for value in values or []:
        text = str(value or "").strip()
        if text and text not in result:
            result.append(text)
    return result


def _blank(value: Any) -> str | None:
    text = str(value or "").strip()
    return text or None


def _decimal_or_none(value: Any) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _number_or_none(value: Any) -> float | int | None:
    if value in (None, ""):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return int(number) if number.is_integer() else number


def _int_or_default(value: Any, default: int) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError):
        return default
    return max(1, min(result, 10))
