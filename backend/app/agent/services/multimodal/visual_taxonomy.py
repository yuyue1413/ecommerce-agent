from __future__ import annotations

from typing import Any

from app.modules.catalog.catalog_taxonomy import normalize_category, product_type_by_id, resolve_product_type


IMAGE_SAME_PRODUCT_KEYWORDS = (
    "图片中的商品",
    "图中的商品",
    "图片里",
    "图里",
    "这张图",
    "这张照片",
    "看图",
    "识图",
    "找同款",
    "同款",
    "一样的",
    "这款",
)

SHOPPING_KEYWORDS = (
    "推荐",
    "买",
    "商品",
    "同款",
    "相似款",
    "价格",
    "预算",
    "加购",
    "购物车",
    "护肤",
    "精华",
    "洗面奶",
    "饮料",
    "手机",
    "新机",
    "电脑",
    "耳机",
    "衣服",
    "鞋",
    "包",
)

NON_SHOPPING_KEYWORDS = (
    "python",
    "Python",
    "爬虫",
    "代码",
    "脚本",
    "论文",
    "数学题",
    "历史故事",
    "写一篇",
)


# 弱任务词：可以保留在 query 末尾，但不能主导召回
WEAK_SAME_PRODUCT_QUERY_TERMS = {
    "找一找这个商品",
    "找一找图片中的商品",
    "找一找这个",
    "图片同款",
    "同款商品",
    "相似款",
    "这个商品",
    "这款商品",
}


PUMP_TERMS = (
    "泵头",
    "金属泵头",
    "银色金属泵头",
    "银色泵头",
    "按压泵",
    "泵式",
    "压泵",
)

DROPPER_TERMS = (
    "滴管",
    "滴管设计",
    "滴管瓶",
)

GOLD_TERMS = (
    "金色",
    "金色瓶盖",
    "金色盖子",
)

SILVER_TERMS = (
    "银色",
    "银色金属泵头",
    "银色泵头",
    "银色瓶盖",
)

AMBER_BROWN_TERMS = (
    "琥珀色",
    "琥珀色瓶身",
    "棕色",
    "棕色瓶身",
    "棕色瓶",
)

BLACK_TERMS = (
    "黑色",
    "黑色瓶身",
    "黑色渐变",
    "黑色渐变瓶身",
)

CYLINDRICAL_TERMS = (
    "圆柱",
    "圆柱形",
    "圆柱形设计",
    "圆柱形瓶身",
)

SQUARE_TERMS = (
    "方形",
    "方形瓶身",
    "矩形",
    "矩形瓶身",
)

TRANSPARENT_TERMS = (
    "透明",
    "透明底部",
    "透明瓶身",
)

SKINCARE_PACKAGE_TERMS = (
    "护肤",
    "护肤品",
    "护肤品包装",
    "精华",
    "精华液",
    "瓶身",
    "泵头",
    "滴管",
    "面霜瓶",
    "乳液瓶",
)


def is_image_same_product_request(message: str, *, has_image: bool = False) -> bool:
    text = str(message or "").replace(" ", "")
    if any(keyword in text for keyword in IMAGE_SAME_PRODUCT_KEYWORDS):
        return True
    return bool(has_image and any(keyword in text for keyword in ("找", "看", "识别", "商品", "同款", "相似")))


def looks_like_shopping_request(message: str) -> bool:
    text = str(message or "").strip()
    if not text:
        return False
    if any(keyword in text for keyword in NON_SHOPPING_KEYWORDS):
        return False
    return any(keyword in text for keyword in SHOPPING_KEYWORDS)


def infer_visual_category(
    visual_terms: list[str] | None,
    visual_attributes: dict[str, Any] | None = None,
) -> dict[str, Any]:
    terms = _unique([*(visual_terms or []), *_flatten_visual_attributes(visual_attributes or {})])
    joined = " ".join(terms)

    if not joined:
        return {}

    # 护肤/美妆包装类。注意：这里不再因为出现“瓶身”就固定推成滴管瓶。
    if _has_any(joined, SKINCARE_PACKAGE_TERMS):
        return _standardize_visual_inference(_infer_skincare_packaging(terms), terms)

    if _has_any(joined, ("口红", "唇膏", "唇釉")):
        return _standardize_visual_inference(
            {
                "category": "美妆",
                "subcategory": "唇部彩妆",
                "attributes": {},
                "boost_terms": ["口红", "唇膏", "唇釉"],
                "query_expansion_terms": ["口红", "唇部彩妆"],
            },
            terms,
        )

    if _has_any(joined, ("运动鞋", "鞋底", "鞋带", "跑鞋")):
        return _standardize_visual_inference(
            {
                "category": "鞋靴",
                "subcategory": "运动鞋",
                "attributes": {},
                "boost_terms": ["运动鞋", "跑鞋"],
                "query_expansion_terms": ["运动鞋", "跑鞋"],
            },
            terms,
        )

    return {}


def _infer_skincare_packaging(terms: list[str]) -> dict[str, Any]:
    joined = " ".join(terms)
    attributes: dict[str, Any] = {}

    has_pump = _has_any(joined, PUMP_TERMS)
    has_dropper = _has_any(joined, DROPPER_TERMS)

    if has_pump:
        attributes["package"] = "pump_bottle"
    elif has_dropper:
        attributes["package"] = "dropper_bottle"
    elif "瓶" in joined or "瓶身" in joined:
        attributes["package"] = "bottle"

    if _has_any(joined, SILVER_TERMS):
        if has_pump:
            attributes["pump_color"] = "silver"
        else:
            attributes["cap_color"] = "silver"

    if _has_any(joined, GOLD_TERMS):
        attributes["cap_color"] = "gold"

    if _has_any(joined, BLACK_TERMS):
        attributes["bottle_color"] = "black_gradient" if "渐变" in joined else "black"

    if _has_any(joined, AMBER_BROWN_TERMS):
        attributes["bottle_color"] = "amber_brown"

    if _has_any(joined, CYLINDRICAL_TERMS):
        attributes["shape"] = "cylindrical"

    if _has_any(joined, SQUARE_TERMS):
        attributes["shape"] = "square_or_rectangular"

    if _has_any(joined, TRANSPARENT_TERMS):
        attributes["bottom"] = "transparent"

    boost_terms = _build_skincare_boost_terms(terms, attributes)
    query_expansion_terms = _build_skincare_expansion_terms(terms, attributes)

    return {
        "category": "美妆护肤",
        "subcategory": "精华",
        "core_product_type": "serum",
        "attributes": {},
        "visual_soft_attributes": attributes,
        "boost_terms": boost_terms,
        "query_expansion_terms": query_expansion_terms,
    }


def _build_skincare_boost_terms(terms: list[str], attributes: dict[str, Any]) -> list[str]:
    result: list[str] = ["护肤精华", "精华液"]

    # 视觉词本身优先，是 same_product 最可靠的召回依据
    result.extend(terms)

    package = attributes.get("package")
    if package == "pump_bottle":
        result.extend(["泵头瓶", "按压泵精华", "泵头精华"])
    elif package == "dropper_bottle":
        result.extend(["滴管瓶", "滴管精华"])

    bottle_color = attributes.get("bottle_color")
    if bottle_color == "black_gradient":
        result.extend(["黑色渐变瓶身", "黑色精华瓶"])
    elif bottle_color == "black":
        result.extend(["黑色瓶身", "黑色精华瓶"])
    elif bottle_color == "amber_brown":
        result.extend(["琥珀色瓶身", "棕色瓶身"])

    if attributes.get("pump_color") == "silver":
        result.extend(["银色金属泵头", "银色泵头"])

    if attributes.get("cap_color") == "silver":
        result.extend(["银色瓶盖"])

    if attributes.get("cap_color") == "gold":
        result.extend(["金色瓶盖"])

    if attributes.get("shape") == "cylindrical":
        result.extend(["圆柱形瓶身", "圆柱形设计"])

    if attributes.get("shape") == "square_or_rectangular":
        result.extend(["方形瓶身", "矩形瓶身"])

    if attributes.get("bottom") == "transparent":
        result.extend(["透明底部"])

    cleaned = _remove_conflicting_terms(_unique(result), terms)
    return cleaned[:12]


def _build_skincare_expansion_terms(terms: list[str], attributes: dict[str, Any]) -> list[str]:
    result: list[str] = ["护肤精华", "精华液"]

    package = attributes.get("package")
    if package == "pump_bottle":
        result.extend(["泵头精华", "按压泵精华", "银色泵头精华"])
    elif package == "dropper_bottle":
        result.extend(["滴管精华", "滴管瓶精华"])

    bottle_color = attributes.get("bottle_color")
    if bottle_color == "black_gradient":
        result.extend(["黑色精华瓶", "黑色渐变精华瓶"])
    elif bottle_color == "amber_brown":
        result.extend(["琥珀色精华瓶", "棕色精华瓶"])

    if attributes.get("shape") == "cylindrical":
        result.extend(["圆柱瓶精华液"])

    if attributes.get("bottom") == "transparent":
        result.extend(["透明底部精华瓶"])

    cleaned = _remove_conflicting_terms(_unique(result), terms)
    return cleaned[:8]


def normalize_text_taxonomy(payload: dict[str, Any], *, message: str | None = None) -> dict[str, Any]:
    result = dict(payload or {})
    text = " ".join(
        str(value or "")
        for value in [
            message,
            result.get("query"),
            result.get("search_query"),
            result.get("raw_category"),
            result.get("category"),
        ]
    )
    compact = text.replace(" ", "")

    if "无糖饮料" in compact or ("无糖" in compact and "饮料" in compact):
        result.setdefault("raw_category", result.get("category") or "无糖饮料")
        result["category"] = "食品生活"
        result["subcategory"] = "饮料"
        attributes = dict(result.get("attributes") or {})
        attributes["sugar"] = "zero_or_no_sugar"
        result["attributes"] = attributes
        _extend_terms(result, "preferences", ["无糖"])
        _extend_terms(result, "boost_terms", ["无糖", "零糖", "无蔗糖"])
        _extend_terms(result, "recall_terms", ["无糖饮料", "零糖饮料", "无糖茶", "无糖气泡水"])
        _extend_terms(result, "query_expansion_terms", ["无糖饮料", "零糖饮料", "无蔗糖饮料"])

    if "油皮洗面奶" in compact or ("油皮" in compact and "洗面奶" in compact):
        result.setdefault("raw_category", result.get("category") or "油皮洗面奶")
        result["category"] = "美妆护肤"
        result["subcategory"] = "洁面"
        attributes = dict(result.get("attributes") or {})
        attributes["skin_type"] = "oily"
        result["attributes"] = attributes
        _extend_terms(result, "preferences", ["油皮"])
        _extend_terms(result, "boost_terms", ["控油", "清爽", "深层清洁"])
        _extend_terms(result, "query_expansion_terms", ["油皮洗面奶", "洗面奶", "洁面", "控油洁面", "清爽洁面"])

    # 这里不要再扩展整个护肤大类到“洁面、面霜、眼霜、防晒”等。
    # same_product 场景下，这些大类扩展会严重污染召回。
    if "护肤品" in compact or "美妆护肤" in compact:
        result.setdefault("raw_category", result.get("category") or "护肤品")
        result["category"] = "美妆护肤"
        _extend_terms(result, "query_expansion_terms", ["护肤品", "美妆护肤", "面部护理", "护肤"])

    product_type = resolve_product_type(
        result.get("core_product_type"),
        result.get("subcategory"),
        result.get("category"),
        result.get("raw_category"),
        result.get("query"),
        result.get("search_query"),
        result.get("recall_terms") or [],
        result.get("query_expansion_terms") or [],
    )
    if product_type:
        result["category"] = product_type.get("category")
        result["subcategory"] = product_type.get("subcategory")
        result["core_product_type"] = product_type.get("core_product_type_id") or product_type.get("core_product_type")
        result["core_product_aliases"] = _unique_nonempty(
            [*(result.get("core_product_aliases") or []), *(product_type.get("core_product_aliases") or [])]
        )
        result["taxonomy_path"] = product_type.get("taxonomy_path") or []
        result["blocked_product_types"] = product_type.get("blocked_product_types") or []
        result["allowed_product_type_aliases"] = product_type.get("allowed_product_type_aliases") or []
    else:
        normalized_category = normalize_category(
            result.get("category"),
            raw_category=result.get("raw_category"),
            subcategory=result.get("subcategory"),
        )
        result["category"] = normalized_category
        if not normalized_category:
            result.pop("subcategory", None)
    return _clean_payload_terms(result)


def apply_visual_category_to_payload(payload: dict[str, Any], inferred: dict[str, Any]) -> dict[str, Any]:
    if not inferred:
        return payload

    result = dict(payload or {})

    if inferred.get("category"):
        normalized_category = normalize_category(
            inferred.get("category"),
            raw_category=inferred.get("raw_category"),
            subcategory=inferred.get("subcategory"),
        )
        if normalized_category:
            result["category"] = normalized_category

    if inferred.get("subcategory"):
        result["subcategory"] = inferred["subcategory"]

    product_type = product_type_by_id(inferred.get("core_product_type")) or resolve_product_type(
        inferred.get("core_product_type"),
        inferred.get("subcategory"),
        inferred.get("category"),
        inferred.get("boost_terms") or [],
        inferred.get("query_expansion_terms") or [],
    )
    if product_type:
        result["category"] = product_type.get("category")
        result["subcategory"] = product_type.get("subcategory")
        result["core_product_type"] = product_type.get("core_product_type_id") or product_type.get("core_product_type")
        result["core_product_aliases"] = _unique_nonempty(
            [*(result.get("core_product_aliases") or []), *(product_type.get("core_product_aliases") or [])]
        )
        result["taxonomy_path"] = product_type.get("taxonomy_path") or []
        result["blocked_product_types"] = product_type.get("blocked_product_types") or []
        result["allowed_product_type_aliases"] = product_type.get("allowed_product_type_aliases") or []
        if inferred.get("default_constraint_strength"):
            result["visual_taxonomy_constraint_strength"] = inferred.get("default_constraint_strength")

    visual_soft = dict(result.get("visual_soft_attributes") or {})
    visual_soft.update(inferred.get("attributes") or {})
    visual_soft.update(inferred.get("visual_soft_attributes") or {})
    if visual_soft:
        result["visual_soft_attributes"] = visual_soft
        soft = dict(result.get("soft_attributes") or {})
        soft.update(visual_soft)
        result["soft_attributes"] = soft
        sources = dict(result.get("attribute_sources") or {})
        for key in visual_soft:
            sources.setdefault(str(key), "visual_infer")
        result["attribute_sources"] = sources

    # 先清理旧的冲突视觉词，再加入新的 inferred terms
    visual_terms = _unique(result.get("visual_terms") or [])
    inferred_terms = _unique(inferred.get("boost_terms") or [])
    query_expansion_terms = _unique(inferred.get("query_expansion_terms") or [])

    result["boost_terms"] = _remove_conflicting_terms(
        _unique([*(result.get("boost_terms") or []), *inferred_terms]),
        visual_terms or inferred_terms,
    )

    result["query_expansion_terms"] = _remove_conflicting_terms(
        _unique([*(result.get("query_expansion_terms") or []), *query_expansion_terms]),
        visual_terms or inferred_terms,
    )

    return _clean_payload_terms(result)


def _standardize_visual_inference(inferred: dict[str, Any], terms: list[str]) -> dict[str, Any]:
    if not inferred:
        return {}
    result = dict(inferred)
    product_type = product_type_by_id(result.get("core_product_type")) or resolve_product_type(
        result.get("subcategory"),
        result.get("category"),
        result.get("boost_terms") or [],
        result.get("query_expansion_terms") or [],
        terms,
    )
    if product_type:
        result["category"] = product_type.get("category")
        result["subcategory"] = product_type.get("subcategory")
        result["core_product_type"] = product_type.get("core_product_type_id") or product_type.get("core_product_type")
        result["core_product_aliases"] = product_type.get("core_product_aliases") or []
        result["taxonomy_path"] = product_type.get("taxonomy_path") or []
        result["blocked_product_types"] = product_type.get("blocked_product_types") or []
        result["allowed_product_type_aliases"] = product_type.get("allowed_product_type_aliases") or []
        result["default_constraint_strength"] = product_type.get("default_constraint_strength") or "soft"
    else:
        normalized_category = normalize_category(
            result.get("category"),
            raw_category=result.get("raw_category"),
            subcategory=result.get("subcategory"),
        )
        if normalized_category:
            result["category"] = normalized_category
        else:
            result.pop("category", None)
            result.pop("subcategory", None)
    if result.get("attributes"):
        soft = dict(result.get("visual_soft_attributes") or {})
        soft.update(result.pop("attributes") or {})
        result["visual_soft_attributes"] = soft
    else:
        result.pop("attributes", None)
    return result


def build_same_product_visual_query(
    *,
    query: str,
    category: str | None,
    subcategory: str | None,
    visual_terms: list[str],
    boost_terms: list[str],
) -> str:
    visual_terms = _unique(visual_terms or [])
    cleaned_boost_terms = _remove_conflicting_terms(_unique(boost_terms or []), visual_terms)

    # 如果 query 只是“找一找这个商品”这类弱任务词，就只保留“图片同款”作为尾部提示
    normalized_query = str(query or "").strip()
    if normalized_query in WEAK_SAME_PRODUCT_QUERY_TERMS:
        normalized_query = "图片同款"

    parts = [
        *visual_terms,
        category or "",
        subcategory or "",
        *cleaned_boost_terms,
        normalized_query or "图片同款",
    ]

    return " ".join(_unique_nonempty(parts)[:18]).strip()


def _clean_payload_terms(payload: dict[str, Any]) -> dict[str, Any]:
    result = dict(payload or {})
    for key in ("boost_terms", "query_expansion_terms", "recall_terms", "preferences", "excluded_terms"):
        if key in result:
            result[key] = _unique_nonempty(result.get(key) or [])
    return result


def _remove_conflicting_terms(terms: list[str], visual_terms: list[str]) -> list[str]:
    visual_joined = " ".join(visual_terms or [])
    result = list(terms or [])

    has_pump = _has_any(visual_joined, PUMP_TERMS)
    has_dropper = _has_any(visual_joined, DROPPER_TERMS)

    has_silver = _has_any(visual_joined, SILVER_TERMS)
    has_gold = _has_any(visual_joined, GOLD_TERMS)

    has_black = _has_any(visual_joined, BLACK_TERMS)
    has_amber_brown = _has_any(visual_joined, AMBER_BROWN_TERMS)

    has_cylindrical = _has_any(visual_joined, CYLINDRICAL_TERMS)
    has_square = _has_any(visual_joined, SQUARE_TERMS)

    remove_keywords: list[str] = []

    # 泵头和滴管互斥。当前图中如果明确是泵头，不得再混入滴管瓶。
    if has_pump and not has_dropper:
        remove_keywords.extend(["滴管瓶", "滴管设计", "滴管精华", "滴管瓶精华"])

    if has_dropper and not has_pump:
        remove_keywords.extend(["泵头瓶", "按压泵精华", "泵头精华", "银色泵头精华"])

    # 银色和金色互斥。当前图中如果明确是银色，不得再混入金色瓶盖。
    if has_silver and not has_gold:
        remove_keywords.extend(["金色瓶盖", "金色盖子"])

    if has_gold and not has_silver:
        remove_keywords.extend(["银色金属泵头", "银色泵头", "银色瓶盖", "银色泵头精华"])

    # 黑色和琥珀/棕色互斥。
    if has_black and not has_amber_brown:
        remove_keywords.extend(["琥珀色瓶身", "琥珀色精华瓶", "棕色瓶身", "棕色精华瓶"])

    if has_amber_brown and not has_black:
        remove_keywords.extend(["黑色渐变瓶身", "黑色精华瓶", "黑色渐变精华瓶", "黑色瓶身"])

    # 圆柱和方形互斥。
    if has_cylindrical and not has_square:
        remove_keywords.extend(["方形瓶身", "矩形瓶身"])

    if has_square and not has_cylindrical:
        remove_keywords.extend(["圆柱形瓶身", "圆柱形设计", "圆柱瓶精华液"])

    if remove_keywords:
        result = [term for term in result if not any(keyword and keyword in term for keyword in remove_keywords)]

    return _unique_nonempty(result)


def _extend_terms(payload: dict[str, Any], key: str, values: list[Any]) -> None:
    payload[key] = _unique_nonempty([*(payload.get(key) or []), *values])


def _flatten_visual_attributes(value: dict[str, Any]) -> list[str]:
    terms: list[Any] = []
    for item in value.values():
        if isinstance(item, list):
            terms.extend(item)
        else:
            terms.append(item)
    return _unique_nonempty(terms)


def _has_any(text: str, keywords: tuple[str, ...]) -> bool:
    return any(keyword in text for keyword in keywords)


def _unique(values: list[Any]) -> list[str]:
    return _unique_nonempty(values)


def _unique_nonempty(values: list[Any]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if not text:
            continue
        if text.lower() in {"none", "null", "nan"}:
            continue
        if text not in result:
            result.append(text)
    return result
