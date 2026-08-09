from __future__ import annotations

from typing import Any


INTERNAL_USER_TERMS = {
    "软偏好",
    "硬约束",
    "降级",
    "fallback",
    "RAG",
    "向量",
    "召回",
    "重排",
    "Trace",
    "metadata",
    "工具调用",
}


def build_adjusted_inventory_context(search_degradation: dict[str, Any]) -> str:
    degradation = _degradation_payload(search_degradation)
    reference_terms = _clean_terms(degradation.get("dropped_soft_terms") or [])
    relaxation_notes = _relaxation_notes(degradation)
    if relaxation_notes:
        notes = "；".join(relaxation_notes[:3])
        if reference_terms:
            terms = "、".join(reference_terms[:4])
            return (
                f"这次回复要自然说明：{notes}。我也有参考“{terms}”这些偏好，"
                "所以先整理同类商品里更接近本轮需求的真实商品。"
            )
        return f"这次回复要自然说明：{notes}。然后给用户整理更接近本轮需求的真实商品。"
    if reference_terms:
        terms = "、".join(reference_terms[:4])
        return (
            f"这次回复可以自然说明：我有参考“{terms}”这些偏好，"
            "但当前在售商品里完全贴合的选择不多，所以先整理同品类里更接近本轮需求的真实商品。"
        )
    return "这次回复可以自然说明：当前在售商品里完全贴合所有参考条件的选择不多，所以先整理更接近本轮需求的真实商品。"


def build_adjusted_inventory_fallback(cards: list[dict[str, Any]], search_degradation: dict[str, Any] | None) -> str:
    names = [str(card.get("name") or "").strip() for card in cards[:3] if str(card.get("name") or "").strip()]
    if not search_degradation:
        if not names:
            return "我先按你这次的需求整理了几款可选商品，具体信息以商品卡片为准。"
        return f"我先按你这次的需求整理了这几款：{'、'.join(names)}。具体价格和图片以商品卡片为准。"

    degradation = _degradation_payload(search_degradation)
    reference_terms = _clean_terms(degradation.get("dropped_soft_terms") or [])
    relaxation_notes = _relaxation_notes(degradation)
    if relaxation_notes:
        prefix = "；".join(relaxation_notes[:3]) + "。"
        if reference_terms:
            prefix += f"我也有参考“{'、'.join(reference_terms[:4])}”这些点，先给你整理几款更接近这次需求的真实商品："
        else:
            prefix += "我先给你整理几款更接近这次需求的真实商品："
    elif reference_terms:
        prefix = (
            f"我有优先参考“{'、'.join(reference_terms[:4])}”这些点，"
            "不过目前在售商品里完全贴合的选择不多。先给你整理几款更接近这次需求的真实商品："
        )
    else:
        prefix = "目前在售商品里完全贴合所有参考条件的选择不多。我先给你整理几款更接近这次需求的真实商品："
    if not names:
        return prefix + "具体信息以商品卡片为准。"
    return prefix + f"{'、'.join(names)}。具体价格和图片以商品卡片为准。"


def _relaxation_notes(search_degradation: dict[str, Any]) -> list[str]:
    relaxed = {str(item) for item in search_degradation.get("relaxed_constraints") or []}
    notes: list[str] = []
    if {"min_price", "max_price"} & relaxed:
        notes.append("原预算范围内合适选择不多，我先把价格范围放宽一点做参考")
    if "excluded_terms" in relaxed:
        notes.append("严格避开所有排除条件后选择较少，我先放宽部分排除条件帮你看看")
    if "category" in relaxed:
        notes.append("原细分方向结果较少，我先扩大到相近同类商品")
    return notes


def _degradation_payload(metadata: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(metadata, dict):
        return {}
    nested = metadata.get("search_degradation")
    if isinstance(nested, dict):
        return {**metadata, **nested}
    return metadata


def _clean_terms(values: list[Any]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value or "").strip()
        if not text:
            continue
        if text.startswith("soft_exclude:"):
            text = "不喜欢" + text.removeprefix("soft_exclude:")
        text = text.replace("boost:", "").replace("context:", "").replace("memory:", "")
        if text and text not in INTERNAL_USER_TERMS and text not in seen:
            seen.add(text)
            result.append(text)
    return result
