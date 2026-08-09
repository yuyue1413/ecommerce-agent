from __future__ import annotations

import json
from typing import Any

from app.agent.schemas.intent import UnifiedPlanningDecision


def unified_planning_messages(
    *,
    message: str,
    previous_state: dict[str, Any],
    rule_result: dict[str, Any] | None = None,
    route_decision: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    schema = UnifiedPlanningDecision.model_json_schema()
    content = """
你是电商导购 Agent 的统一规划器，只返回一个合法 JSON object，不要输出解释文本。

你必须一次性完成：意图识别、购物需求抽取、搜索计划、澄清判断、内存读取判断、图片理解判断、下一步路由判断。

LLM 只能分类、抽取参数、规划和解释约束；不得编造商品 ID、名称、价格、图片、库存、评分、SKU、成分、功效或属性。商品事实只能来自后续 PostgreSQL、RAG evidence 或业务 API。

严格输出调用方 schema 兼容 JSON。缺失值使用 JSON null、空数组或 "none"，不要输出字符串 "null"。

规则：
- 当前用户消息优先，历史状态只用于解析“第一个/这个/刚才”等指代。
- 默认不读取长期记忆；只有用户明确要求按历史偏好或记忆推荐时，need_memory_load=true。
- 默认不写入记忆；只有明确记住/删除偏好时，intent="memory"，shopping_intent="memory_action"，next_route="memory"。
- 无图片附件时 need_image_understand=false，image_intent="none"。
- 你输出的 search_plan 会直接传给 search_products；后端不会再帮你按规则扩词、改类目或补召回词。
- category 只能使用数据库主类目：美妆护肤、服饰运动、数码电子、食品生活；不确定时用 null。
- subcategory 承载细分类目，如 衬衫、洁面、防晒、手机、面霜、耳机；不要把细分类放进 category。
- core_product_type 表示用户明确要买的核心商品类型；如果用户明确说“衬衫/手机/洗面奶/面霜/防晒”等目标商品，must_match_product_type=true，taxonomy_path 放主类目到细类路径。
- non_relaxable_constraints 放不可放宽约束，例如核心商品类型、价格上限/下限、用户显式排除条件；relaxable_constraints 只放软偏好或可降级条件。
- query 必须保留用户核心需求词，适合作为检索词；例如“通勤 抗皱 衬衫”“控油 清爽 洗面奶”“拍照好 4000以内 手机”。
- preferences/boost_terms/recall_terms/retrieval_focus 要保留重要软需求，如 通勤、抗皱、清爽、油皮、拍照好。
- hard_constraints 放必须满足的条件，例如 300元以内、4000以内、品牌限定；negative_constraints 放明确不能出现的条件，例如 不含酒精、不要香精；soft_constraints 放可以用于排序但可降级的偏好。
- query_expansion_terms 只能放用户需求的近义词或明确同义词，不要做大类扩展：用户要衬衫时不要加入 T恤/短袖/连衣裙；用户要洗面奶时不要加入 面霜/眼霜/防晒。
- question_type 默认 "recommendation"；除非用户明确是详情、对比或规格问题。
- 有图片且用户表达“同款/图里/图片中的商品/找这款/一样的”时：intent="shopping"，shopping_intent="same_product"，query="图片同款"，recall_terms=["图片同款"]，need_search=true，need_image_understand=true，image_intent="same_product"，next_route="shopping_image"。
- 普通商品推荐：intent="shopping"，shopping_intent="recommend"，need_search=true，search_tool="search_products"，next_route="shopping_text"。
- “拍照好的手机/拍照强的手机”是手机拍摄能力需求，不是图片搜索；无图片附件时 need_image_understand=false。
- 商品对比：intent="compare"，shopping_intent="compare"，next_route="compare"；如果是品类/品牌泛对比且需要商品检索，need_search=true。
- 购物车操作：intent="cart"，shopping_intent="cart_action"，next_route="cart"，need_search=false。
- 身份和帮助：intent="static_response"，static_type="identity" 或 "help"，next_route="static"。
- 非电商但可礼貌回答的普通助手问题：intent="general_assistant"，next_route="general"，不搜索商品。
- 与电商导购无关且不应处理的请求：intent="out_of_scope"，next_route="out_of_scope"。
- 只有需求过宽且缺少关键条件会显著影响推荐质量时，need_clarification=true，next_route="clarify"。

Hybrid Router 规则：
- 如果输入包含 rule_result，它是规则解析出的候选 planning，不是商品事实。
- 如果 route_decision.route="rule_assisted_llm"，优先基于 rule_result 补全复杂偏好、retrieval_focus、query_expansion_terms 和必要纠错，不要重做整份 planning。
- 不得删除 rule_result 中用户显式表达的硬约束：min_price、max_price、brand、excluded_terms、negative_constraints、core_product_type、must_match_product_type、non_relaxable_constraints。
- 如果你认为规则结果有冲突，只能在保持显式硬约束的前提下修正软偏好或补充召回词。
""".strip()
    return [
        {"role": "system", "content": content},
        {
            "role": "user",
            "content": json.dumps(
                {
                    "message": message,
                    "previous_state": previous_state,
                    "rule_result": rule_result or {},
                    "route_decision": route_decision or {},
                    "schema": schema,
                    "required_shape": required_shape(),
                },
                ensure_ascii=False,
                default=str,
            ),
        },
    ]


def required_shape() -> dict[str, Any]:
    return {
        "intent": "shopping | static_response | cart | compare | general_assistant | out_of_scope | unknown",
        "shopping_intent": "recommend | same_product | detail | compare | cart_action | none",
        "static_type": "identity | help | none",
        "confidence": 0.0,
        "normalized_user_need": "",
        "search_plan": {
            "query": "",
            "raw_category": None,
            "category": None,
            "subcategory": None,
            "brand": None,
            "min_price": None,
            "max_price": None,
            "preferences": [],
            "excluded_terms": [],
            "boost_terms": [],
            "query_expansion_terms": [],
            "recall_terms": [],
            "retrieval_focus": [],
            "question_type": "recommendation",
            "core_product_type": None,
            "core_product_aliases": [],
            "must_match_product_type": False,
            "taxonomy_path": [],
            "blocked_product_types": [],
            "allowed_product_type_aliases": [],
            "attributes": {},
            "hard_constraints": [],
            "soft_constraints": [],
            "negative_constraints": [],
            "inferred_constraints": [],
            "relaxable_constraints": [],
            "non_relaxable_constraints": [],
            "recommendation_limit": 3,
        },
        "execution_plan": {
            "need_search": False,
            "search_tool": "search_products | none",
            "need_memory_load": False,
            "memory_mode": "skip | non_blocking | blocking",
            "need_image_understand": False,
            "image_intent": "same_product | similar_style | visual_attribute | none",
            "need_clarification": False,
            "clarification_question": None,
            "next_route": "static | general | out_of_scope | shopping_text | shopping_image | cart | compare | clarify | compose | blocked",
        },
    }
