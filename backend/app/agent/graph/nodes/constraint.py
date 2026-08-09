from collections.abc import AsyncIterator
from time import perf_counter
from typing import Any

from app.agent.graph.nodes.base import BaseNode
from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext
from app.agent.schemas.intent import RouteIntent
from app.agent.services.clarification_service import extract_clarification_filters
from app.agent.services.recommendation.domain import current_domain_from_analysis
from app.agent.services.multimodal.visual_taxonomy import (
    apply_visual_category_to_payload,
    build_same_product_visual_query,
    infer_visual_category,
    normalize_text_taxonomy,
)


class ConstraintMergeNode(BaseNode):
    trace_step = "constraint_merge"
    status_stage = "constraint_merge"
    status_text = "正在整理检索条件"

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        started_at = perf_counter()
        if state.router_decision is None or state.router_decision.intent != RouteIntent.SHOPPING:
            if False:
                yield AgentOutputEvent("noop")
            return

        clarification_filter = extract_clarification_filters(getattr(state.request, "clarification_answer", None))
        if clarification_filter:
            state.analysis["clarification_filter"] = clarification_filter
            state.current_state["clarification_filter"] = clarification_filter

        planning_constraints = _constraints_from_unified_plan(state, clarification_filter)
        if planning_constraints is not None:
            state.effective_constraints = planning_constraints
            state.constraint_conflicts = []
            state.analysis["effective_constraints"] = planning_constraints
            state.current_state["effective_constraints"] = planning_constraints
            await context.record_trace(
                trace_id=state.trace_id,
                session_id=state.session_id,
                user_id=state.chat_user_id,
                step_name=self.trace_step,
                status="success",
                latency_ms=round((perf_counter() - started_at) * 1000),
                tool_args={
                    "input_summary": "普通文本搜索直接使用 UnifiedPlanning.search_plan",
                    "decision": {
                        "conflicts": [],
                        "priority": "unified_planning.search_plan",
                        "rule_expansion": False,
                    },
                    "search_constraints": planning_constraints,
                },
                observation_summary=f"constraints={_constraint_summary(planning_constraints)}",
            )
            if False:
                yield AgentOutputEvent("noop")
            return

        constraints, conflicts = merge_effective_constraints(
            message=state.request.message,
            analysis=state.analysis,
            rewrite=state.search_rewrite or state.analysis.get("search_rewrite") or {},
            previous_state=state.current_state.get("scoped_previous_state") or {},
            clarification_filter=clarification_filter or state.analysis.get("clarification_filter") or {},
        )
        state.effective_constraints = constraints
        state.constraint_conflicts = conflicts
        state.analysis["effective_constraints"] = constraints
        state.analysis["constraint_conflicts"] = conflicts
        state.current_state["effective_constraints"] = constraints

        await context.record_trace(
            trace_id=state.trace_id,
            session_id=state.session_id,
            user_id=state.chat_user_id,
            step_name=self.trace_step,
            status="success",
            latency_ms=round((perf_counter() - started_at) * 1000),
            tool_args={
                "input_summary": "按当前输入优先级合并检索约束",
                "decision": {
                    "conflicts": conflicts,
                    "budget_cleared": constraints.get("budget_cleared", False),
                    "priority": "current_input > clarification > task_state > long_term_soft",
                },
                "search_constraints": constraints,
            },
            observation_summary=f"constraints={_constraint_summary(constraints)}",
        )
        if False:
            yield AgentOutputEvent("noop")


def _constraints_from_unified_plan(
    state: AgentGraphState,
    clarification_filter: dict[str, Any] | None,
) -> dict[str, Any] | None:
    execution_plan = (
        state.analysis.get("execution_plan") if isinstance(state.analysis.get("execution_plan"), dict) else {}
    )
    if execution_plan.get("next_route") != "shopping_text":
        return None
    planning = state.current_state.get("unified_planning") if isinstance(state.current_state, dict) else {}
    search_plan = planning.get("search_plan") if isinstance(planning, dict) else None
    if not isinstance(search_plan, dict):
        return None

    constraints = {
        "query": str(search_plan.get("query") or state.analysis.get("query") or state.request.message).strip(),
        "search_query": str(search_plan.get("query") or state.analysis.get("query") or state.request.message).strip(),
        "raw_category": _blank_to_none(search_plan.get("raw_category")),
        "category": _blank_to_none(search_plan.get("category")),
        "subcategory": _blank_to_none(search_plan.get("subcategory")),
        "brand": _blank_to_none(search_plan.get("brand")),
        "min_price": _number_or_none(search_plan.get("min_price")),
        "max_price": _number_or_none(search_plan.get("max_price")),
        "preferences": _unique(search_plan.get("preferences") or []),
        "excluded_terms": _unique(search_plan.get("excluded_terms") or []),
        "boost_terms": _unique(search_plan.get("boost_terms") or []),
        "query_expansion_terms": _unique(search_plan.get("query_expansion_terms") or []),
        "recall_terms": _unique(search_plan.get("recall_terms") or []),
        "retrieval_focus": _unique(search_plan.get("retrieval_focus") or []),
        "question_type": _blank_to_none(search_plan.get("question_type")) or "recommendation",
        "attributes": dict(search_plan.get("attributes") or {})
        if isinstance(search_plan.get("attributes"), dict)
        else {},
        "hard_constraints": _unique(search_plan.get("hard_constraints") or []),
        "soft_constraints": _unique(search_plan.get("soft_constraints") or []),
        "image_refs": _unique(state.analysis.get("image_refs") or []),
        "image_intent": str(execution_plan.get("image_intent") or "none"),
        "visual_terms": [],
        "visual_attributes": {},
        "constraint_sources": {
            "query": "unified_planning",
            "category": "unified_planning",
            "subcategory": "unified_planning",
            "terms": "unified_planning",
        },
        "source_priority": ["unified_planning"],
        "search_arg_source_map": _search_arg_source_map(search_plan),
        "recommendation_limit": _int_or_default(search_plan.get("recommendation_limit"), 3),
    }
    _apply_clarification_filter(constraints, clarification_filter or {})
    min_price = _number_or_none(constraints.get("min_price"))
    max_price = _number_or_none(constraints.get("max_price"))
    constraints["min_price"] = min_price
    constraints["max_price"] = max_price
    if min_price is not None and max_price is not None and min_price > max_price:
        constraints["constraint_conflicts"] = [{"type": "budget_range", "min_price": min_price, "max_price": max_price}]
    return constraints


def _search_arg_source_map(search_plan: dict[str, Any]) -> dict[str, str]:
    source_map: dict[str, str] = {}
    for key, value in search_plan.items():
        if value in (None, "", [], {}):
            continue
        source_map[str(key)] = "unified_planning"
    return source_map


def merge_effective_constraints(
    *,
    message: str,
    analysis: dict[str, Any],
    rewrite: dict[str, Any],
    previous_state: dict[str, Any],
    clarification_filter: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    current_domain = current_domain_from_analysis(analysis, rewrite)
    constraints: dict[str, Any] = {
        "query": rewrite.get("search_query") or analysis.get("query") or message,
        "category": rewrite.get("category") or analysis.get("category"),
        "subcategory": rewrite.get("subcategory") or analysis.get("subcategory"),
        "raw_category": rewrite.get("raw_category") or analysis.get("raw_category"),
        "brand": None,
        "min_price": None,
        "max_price": None,
        "attributes": {},
        "soft_attributes": {},
        "attribute_sources": {},
        "excluded_terms": [],
        "boost_terms": list(rewrite.get("boost_terms") or []),
        "query_expansion_terms": _unique(
            [*(analysis.get("query_expansion_terms") or []), *(rewrite.get("query_expansion_terms") or [])]
        )[:24],
        "image_refs": _unique([*(analysis.get("image_refs") or []), *(rewrite.get("image_refs") or [])])[:3],
        "image_intent": rewrite.get("image_intent") or analysis.get("image_intent"),
        "visual_terms": _unique([*(analysis.get("visual_terms") or []), *(rewrite.get("visual_terms") or [])])[:16],
        "visual_attributes": _merge_dicts(analysis.get("visual_attributes"), rewrite.get("visual_attributes")),
        "ranking_hints": [],
        "user_need_terms": list(rewrite.get("user_need_terms") or []),
        "source_priority": ["current_input", "clarification", "task_state", "long_term_soft"],
        "constraint_sources": {},
        "default_budget_applied": False,
    }
    conflicts: list[dict[str, Any]] = []

    constraint_scope = previous_state.get("constraint_scope") if isinstance(previous_state, dict) else {}
    inherited_constraints_applied = bool(
        isinstance(constraint_scope, dict)
        and constraint_scope.get("inherited") is True
        and constraint_scope.get("mode") == "same_task"
    )
    task_constraints = previous_state.get("effective_constraints") if inherited_constraints_applied else {}
    if isinstance(task_constraints, dict) and task_constraints:
        _apply_lower_priority_constraints(constraints, task_constraints)
    constraints["constraint_scope"] = constraint_scope or {"mode": "current_input"}
    constraints["inherited_constraints_applied"] = inherited_constraints_applied

    _apply_clarification_filter(constraints, clarification_filter)

    for key in ("category", "brand"):
        value = analysis.get(key) or rewrite.get(key)
        if value not in (None, ""):
            constraints[key] = value

    budget_cleared = _budget_clear_requested(message)
    if budget_cleared:
        constraints["min_price"] = None
        constraints["max_price"] = None
        constraints["budget_cleared"] = True
    else:
        for key in ("min_price", "max_price"):
            value = analysis.get(key) if analysis.get(key) is not None else rewrite.get(key)
            if value is not None:
                constraints[key] = value
                constraints["constraint_sources"][key] = "current_input"
        _apply_default_budget_from_memory(constraints, analysis, current_domain)

    explicit_exclusions = analysis.get("excluded_terms") or rewrite.get("excluded_terms") or []
    if explicit_exclusions:
        constraints["excluded_terms"] = _unique(explicit_exclusions)

    attributes = dict(constraints.get("attributes") or {})
    attributes.update(analysis.get("attributes") or {})
    attributes.update(rewrite.get("attributes") or {})
    constraints["attributes"] = {key: value for key, value in attributes.items() if value not in (None, "")}

    if constraints.get("image_intent") == "same_product" and constraints.get("visual_terms"):
        inferred = infer_visual_category(
            constraints.get("visual_terms") or [], constraints.get("visual_attributes") or {}
        )
        if inferred:
            constraints = apply_visual_category_to_payload(constraints, inferred)
            subcategory = constraints.get("subcategory")
            constraints["query"] = build_same_product_visual_query(
                query=str(constraints.get("query") or "图片同款"),
                category=constraints.get("category"),
                subcategory=subcategory,
                visual_terms=constraints.get("visual_terms") or [],
                boost_terms=constraints.get("boost_terms") or [],
            )
            constraints["visual_category_infer"] = inferred

    constraints = normalize_text_taxonomy(constraints, message=message)
    constraints = _split_hard_and_soft_attributes(constraints)
    _apply_soft_attribute_terms(constraints)
    _remove_excluded_terms_from_positive_terms(constraints)

    min_price = _number_or_none(constraints.get("min_price"))
    max_price = _number_or_none(constraints.get("max_price"))
    if min_price is not None:
        constraints["min_price"] = min_price
    if max_price is not None:
        constraints["max_price"] = max_price
    if min_price is not None and max_price is not None and min_price > max_price:
        conflicts.append({"type": "budget_range", "min_price": min_price, "max_price": max_price})

    return constraints, conflicts


def _apply_default_budget_from_memory(
    constraints: dict[str, Any],
    analysis: dict[str, Any],
    current_domain: str,
) -> None:
    memory_constraints = ((analysis.get("recommendation_signals") or {}).get("memory") or {}).get("constraints") or {}
    memory_domain = str(
        ((analysis.get("recommendation_signals") or {}).get("memory") or {}).get("domain") or ""
    ).strip()
    if not current_domain or current_domain == "general":
        return
    budgets = memory_constraints.get("budgets")
    default_min = None
    default_max = None
    if isinstance(budgets, dict):
        domain_budget = budgets.get(current_domain)
        if isinstance(domain_budget, dict):
            default_min = domain_budget.get("min", domain_budget.get("min_price"))
            default_max = domain_budget.get("max", domain_budget.get("max_price"))
    elif memory_domain == current_domain:
        default_min = memory_constraints.get("default_min_price")
        default_max = memory_constraints.get("default_max_price")
    else:
        return
    applied = False
    if constraints.get("min_price") is None and default_min is not None:
        constraints["min_price"] = default_min
        constraints["constraint_sources"]["min_price"] = "long_term_soft_default"
        applied = True
    if constraints.get("max_price") is None and default_max is not None:
        constraints["max_price"] = default_max
        constraints["constraint_sources"]["max_price"] = "long_term_soft_default"
        applied = True
    if applied:
        constraints["default_budget_applied"] = True


def _apply_lower_priority_constraints(target: dict[str, Any], source: dict[str, Any]) -> None:
    for key in ("category", "brand", "min_price", "max_price"):
        if target.get(key) in (None, "") and source.get(key) not in (None, ""):
            target[key] = source[key]
    if not target.get("attributes") and isinstance(source.get("attributes"), dict):
        target["attributes"] = dict(source["attributes"])
    if not target.get("soft_attributes") and isinstance(source.get("soft_attributes"), dict):
        target["soft_attributes"] = dict(source["soft_attributes"])
    if not target.get("excluded_terms") and isinstance(source.get("excluded_terms"), list):
        target["excluded_terms"] = list(source["excluded_terms"])
    if not target.get("visual_terms") and isinstance(source.get("visual_terms"), list):
        target["visual_terms"] = list(source["visual_terms"])
    if not target.get("visual_attributes") and isinstance(source.get("visual_attributes"), dict):
        target["visual_attributes"] = dict(source["visual_attributes"])
    if not target.get("image_intent") and source.get("image_intent"):
        target["image_intent"] = source["image_intent"]


def _apply_clarification_filter(target: dict[str, Any], filter_data: dict[str, Any]) -> None:
    if not isinstance(filter_data, dict):
        return
    if "price_min" in filter_data:
        target["min_price"] = filter_data.get("price_min")
    if "price_max" in filter_data:
        target["max_price"] = filter_data.get("price_max")
    if filter_data.get("brand"):
        target["brand"] = filter_data["brand"]
    if filter_data.get("sub_category") and not target.get("category"):
        target["category"] = filter_data["sub_category"]
    if isinstance(filter_data.get("excluded_terms"), list):
        target["excluded_terms"] = filter_data["excluded_terms"]
    attributes = dict(target.get("attributes") or {})
    for key, value in filter_data.items():
        if key.startswith("attribute.") and value not in (None, ""):
            attributes[key.split(".", 1)[1]] = value
    target["attributes"] = attributes


def _split_hard_and_soft_attributes(constraints: dict[str, Any]) -> dict[str, Any]:
    result = dict(constraints)
    raw_attributes = result.get("attributes") if isinstance(result.get("attributes"), dict) else {}
    raw_soft = result.get("soft_attributes") if isinstance(result.get("soft_attributes"), dict) else {}
    image_intent = str(result.get("image_intent") or "").strip()
    hard: dict[str, Any] = {}
    soft: dict[str, Any] = dict(raw_soft)
    sources: dict[str, str] = dict(result.get("attribute_sources") or {})
    for key, value in raw_attributes.items():
        if value in (None, "", [], {}):
            continue
        clean_key = str(key).strip()
        if _is_soft_attribute(clean_key, image_intent=image_intent):
            soft[clean_key] = value
            sources.setdefault(clean_key, "visual_infer" if image_intent == "same_product" else "current_input")
        else:
            hard[clean_key] = value
            sources.setdefault(clean_key, "current_input")
    result["attributes"] = hard
    result["soft_attributes"] = {key: value for key, value in soft.items() if value not in (None, "", [], {})}
    result["attribute_sources"] = sources
    return result


def _is_soft_attribute(key: str, *, image_intent: str) -> bool:
    soft_keys = {
        "skin_type",
        "effect",
        "effects",
        "efficacy",
        "suitable_for",
        "suitable_groups",
        "risk_groups",
        "package",
        "packaging",
        "container",
        "container_type",
        "cap_color",
        "cap_shape",
        "cap_material",
        "pump_color",
        "pump_material",
        "bottle_color",
        "bottle_shape",
        "bottle_type",
        "bottom",
        "bottom_color",
        "lid_color",
        "lid_shape",
        "material",
        "style",
        "pattern",
        "color",
        "colors",
        "shape",
        "scene",
    }
    if key in soft_keys:
        return True
    if image_intent == "same_product" and key in {
        "size",
        "texture",
        "finish",
        "decoration",
        "logo_position",
    }:
        return True
    return False


def _apply_soft_attribute_terms(constraints: dict[str, Any]) -> None:
    terms: list[Any] = []
    soft = constraints.get("soft_attributes") if isinstance(constraints.get("soft_attributes"), dict) else {}
    skin_type = str(soft.get("skin_type") or "").strip()
    if skin_type in {"oily", "油皮"}:
        terms.extend(["油皮", "控油", "清爽", "清爽不紧绷"])
    for key, value in soft.items():
        if key == "skin_type":
            continue
        terms.extend(_attribute_terms(key, value))
    if terms:
        constraints["boost_terms"] = _unique([*(constraints.get("boost_terms") or []), *terms])
        constraints["query_expansion_terms"] = _unique([*(constraints.get("query_expansion_terms") or []), *terms])[:24]


def _attribute_terms(key: str, value: Any) -> list[str]:
    if isinstance(value, list):
        values = value
    else:
        values = [value]
    result = []
    for item in values:
        text = str(item or "").strip()
        if not text:
            continue
        aliases = {
            "dropper_bottle": ["滴管瓶", "滴管设计"],
            "pump_bottle": ["泵头瓶", "按压泵"],
            "amber_brown": ["琥珀色瓶身", "棕色瓶身"],
            "black_gradient": ["黑色渐变瓶身", "黑色瓶身"],
            "gold": ["金色瓶盖"],
            "silver": ["银色", "金属色"],
            "cylindrical": ["圆柱形", "圆柱瓶身"],
            "square_or_rectangular": ["方形瓶身", "矩形瓶身"],
            "transparent": ["透明"],
        }.get(text)
        result.extend(aliases or [text])
    return result


def _remove_excluded_terms_from_positive_terms(constraints: dict[str, Any]) -> None:
    excluded_terms = _unique(constraints.get("excluded_terms") or [])
    if not excluded_terms:
        return
    for key in ("query_expansion_terms", "boost_terms", "user_need_terms"):
        values = constraints.get(key) or []
        constraints[key] = [
            str(value).strip()
            for value in values
            if str(value).strip() and not _matches_excluded(str(value), excluded_terms)
        ]


def _matches_excluded(value: str, excluded_terms: list[str]) -> bool:
    return any(term and (term in value or value in term) for term in excluded_terms)


def _budget_clear_requested(message: str) -> bool:
    text = message.replace(" ", "")
    return any(token in text for token in ["不限预算", "不限制预算", "预算不限", "贵一点也行", "价格不限"])


def _constraint_summary(constraints: dict[str, Any]) -> str:
    parts = [str(constraints.get("query") or "")]
    if constraints.get("category"):
        parts.append(f"category={constraints['category']}")
    if constraints.get("max_price") is not None:
        parts.append(f"max={constraints['max_price']}")
    if constraints.get("excluded_terms"):
        parts.append(f"exclude={','.join(map(str, constraints['excluded_terms']))}")
    return " ".join(part for part in parts if part)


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
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return parsed if parsed > 0 else default


def _blank_to_none(value: Any) -> str | None:
    text = str(value or "").strip()
    return text or None


def _unique(values: list[Any]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value).strip()
        if text and text not in result:
            result.append(text)
    return result


def _merge_dicts(*values: Any) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    for value in values:
        if isinstance(value, dict):
            merged.update({key: item for key, item in value.items() if item not in (None, "", [])})
    return merged
