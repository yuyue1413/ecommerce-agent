from typing import Any

from app.agent.graph.state import AgentGraphState, ToolRequest
from app.agent.schemas.intent import CartActionType
from app.modules.chat.attachment_service import local_attachment_data_url_from_url
from app.modules.chat.url_service import normalize_external_image_url


def merge_clarification_filter(rewrite: dict[str, Any], analysis: dict[str, Any]) -> dict[str, Any]:
    merged = dict(rewrite)
    filter_data = analysis.get("clarification_filter") if isinstance(analysis.get("clarification_filter"), dict) else {}
    if "price_min" in filter_data and filter_data.get("price_min") is None:
        merged["min_price"] = None
    elif filter_data.get("price_min") is not None and analysis.get("min_price") is None:
        merged["min_price"] = filter_data["price_min"]
    if "price_max" in filter_data and filter_data.get("price_max") is None:
        merged["max_price"] = None
    elif filter_data.get("price_max") is not None and analysis.get("max_price") is None:
        merged["max_price"] = filter_data["price_max"]
    if filter_data.get("brand") and not analysis.get("brand"):
        merged["brand"] = filter_data["brand"]
    if filter_data.get("sub_category") and not merged.get("category"):
        merged["category"] = filter_data["sub_category"]
    if isinstance(filter_data.get("excluded_terms"), list):
        merged["excluded_terms"] = filter_data["excluded_terms"]

    attributes = dict(merged.get("attributes") or {})
    for key, value in filter_data.items():
        if key.startswith("attribute.") and value not in (None, ""):
            attributes[key.split(".", 1)[1]] = value
    if attributes:
        merged["attributes"] = attributes
    return merged


def split_search_attributes(search_args: dict[str, Any], *, image_intent: Any) -> dict[str, Any]:
    result = dict(search_args or {})
    raw_attributes = result.get("attributes") if isinstance(result.get("attributes"), dict) else {}
    raw_soft = result.get("soft_attributes") if isinstance(result.get("soft_attributes"), dict) else {}
    hard: dict[str, Any] = {}
    soft: dict[str, Any] = dict(raw_soft)
    sources: dict[str, str] = dict(result.get("attribute_sources") or {})
    intent_text = str(image_intent or result.get("image_intent") or "").strip()
    for key, value in raw_attributes.items():
        if value in (None, "", [], {}):
            continue
        clean_key = str(key).strip()
        if _is_soft_attribute(clean_key, image_intent=intent_text):
            soft[clean_key] = value
            sources.setdefault(clean_key, "visual_infer" if intent_text == "same_product" else "current_input")
        else:
            hard[clean_key] = value
            sources.setdefault(clean_key, "current_input")
    result["attributes"] = hard
    result["soft_attributes"] = {key: value for key, value in soft.items() if value not in (None, "", [], {})}
    result["attribute_sources"] = sources
    return result


def search_constraints_from_requests(requests: list[ToolRequest]) -> dict[str, Any]:
    for request in requests:
        if request.name == "search_products":
            return request.args
    return {}


def signal_terms(signal: Any) -> list[str]:
    if not isinstance(signal, dict):
        return []
    return unique(signal.get("query_boost_terms") or [])


def image_refs_from_state(
    state: AgentGraphState,
    *,
    analysis: dict[str, Any],
    rewrite: dict[str, Any],
    search_args: dict[str, Any],
) -> list[str]:
    refs: list[Any] = []
    refs.extend(search_args.get("image_refs") or [])
    refs.extend(rewrite.get("image_refs") or [])
    refs.extend(analysis.get("image_refs") or [])
    for attachment in getattr(state.request, "attachments", []) or []:
        if getattr(attachment, "type", "") == "image":
            refs.append(getattr(attachment, "url", ""))
    return unique(refs)[:3]


def valid_external_image_refs(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value or "").strip()
        data_url = local_attachment_data_url_from_url(text)
        url = data_url or normalize_external_image_url(text)
        if url and url not in result:
            result.append(url)
    return result[:3]


def image_unavailable_reason(
    *,
    state: AgentGraphState,
    analysis: dict[str, Any],
    rewrite: dict[str, Any],
    raw_image_refs: list[str],
    image_refs: list[str],
    image_intent: Any,
    visual_terms: list[str],
    visual_attributes: dict[str, Any],
) -> str | None:
    if not _requires_image_search(
        message=state.request.message,
        analysis=analysis,
        rewrite=rewrite,
        raw_image_refs=raw_image_refs,
        image_intent=image_intent,
    ):
        return None

    image_result = analysis.get("image_understanding")
    if isinstance(image_result, dict):
        reason = str(image_result.get("reason") or "").strip()
        if reason in {"vision_llm_failed", "no_supported_image_refs"}:
            return reason

    if raw_image_refs and not image_refs:
        return "no_supported_image_refs"
    if not raw_image_refs:
        return "image_missing"

    has_visual_signal = bool(visual_terms or _has_visual_attributes(visual_attributes))
    if not isinstance(image_result, dict) and not has_visual_signal:
        return "image_understanding_unavailable"
    return None


def unique(values: list[Any]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value).strip()
        if text and text not in result:
            result.append(text)
    return result


def remove_excluded_terms(values: list[Any], excluded_terms: list[Any]) -> list[str]:
    excludes = unique(excluded_terms)
    if not excludes:
        return unique(values)
    result: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if not text:
            continue
        if any(term and (term in text or text in term) for term in excludes):
            continue
        if text not in result:
            result.append(text)
    return result


def merge_dicts(*values: Any) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    for value in values:
        if isinstance(value, dict):
            merged.update({key: item for key, item in value.items() if item not in (None, "", [])})
    return merged


def direct_cart_item_id(refs: list[dict[str, Any]]) -> str | None:
    for ref in refs or []:
        if str(ref.get("type") or "").strip() == "item_id":
            value = str(ref.get("value") or ref.get("item_id") or "").strip()
            if value:
                return value
    return None


def cart_action_event_value(action: CartActionType) -> str:
    if action == CartActionType.ADD:
        return "add"
    if action == CartActionType.REMOVE:
        return "remove"
    if action == CartActionType.UPDATE_QUANTITY:
        return "update_quantity"
    if action == CartActionType.VIEW:
        return "view"
    return action.value


def _is_soft_attribute(key: str, *, image_intent: str) -> bool:
    if key in {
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
    }:
        return True
    return image_intent == "same_product" and key in {
        "size",
        "texture",
        "finish",
        "decoration",
        "logo_position",
    }


def _requires_image_search(
    *,
    message: str,
    analysis: dict[str, Any],
    rewrite: dict[str, Any],
    raw_image_refs: list[str],
    image_intent: Any,
) -> bool:
    intent_text = str(image_intent or "").strip()
    if intent_text in {"same_product", "similar_style", "visual_attribute"}:
        return True
    focus = {str(item).strip().lower() for item in (rewrite.get("retrieval_focus") or [])}
    if {"image", "visual", "same_product", "similar_style"} & focus:
        return True
    query_text = " ".join(
        [
            str(message or ""),
            str(analysis.get("query") or ""),
            str(rewrite.get("search_query") or rewrite.get("query") or ""),
        ]
    )
    if raw_image_refs and not str(message or "").strip():
        return True
    if not raw_image_refs:
        return False
    image_keywords = (
        "看图",
        "图片",
        "照片",
        "图里",
        "这张图",
        "这张照片",
        "以图",
        "按图",
        "识图",
        "找同款",
        "同款",
        "相似款",
        "类似款",
    )
    if any(keyword in query_text for keyword in image_keywords):
        return True
    return False


def _has_visual_attributes(value: dict[str, Any]) -> bool:
    for item in value.values():
        if isinstance(item, list) and any(str(term).strip() for term in item):
            return True
        if not isinstance(item, list) and str(item or "").strip():
            return True
    return False
