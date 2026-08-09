from unittest import IsolatedAsyncioTestCase, TestCase

from pydantic import ValidationError

from app.agent.schemas.intent import UnifiedIntent, UnifiedPlanningDecision, UnifiedShoppingIntent
from app.agent.services.hot_query_cache import clear_hot_query_caches
from app.agent.services.planning.service import deterministic_unified_planning, plan_message_with_unified_llm


IMAGE_SAME_PRODUCT_DECISION = {
    "intent": "shopping",
    "shopping_intent": "same_product",
    "static_type": "none",
    "confidence": 0.95,
    "normalized_user_need": "查找图片中的对应商品",
    "search_plan": {
        "query": "图片同款",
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
        "recall_terms": ["图片同款"],
        "attributes": {},
        "hard_constraints": [],
        "soft_constraints": [],
        "recommendation_limit": 3,
    },
    "execution_plan": {
        "need_search": True,
        "search_tool": "search_products",
        "need_memory_load": False,
        "memory_mode": "skip",
        "need_image_understand": True,
        "image_intent": "same_product",
        "need_clarification": False,
        "clarification_question": None,
        "next_route": "shopping_image",
    },
}


class UnifiedPlanningDecisionValidationTest(TestCase):
    def test_valid_target_json_passes(self):
        decision = UnifiedPlanningDecision.model_validate(IMAGE_SAME_PRODUCT_DECISION)

        self.assertEqual(UnifiedIntent.SHOPPING, decision.intent)
        self.assertEqual(UnifiedShoppingIntent.SAME_PRODUCT, decision.shopping_intent)
        self.assertEqual("shopping_image", decision.execution_plan.next_route.value)

    def test_invalid_enum_fails_validation(self):
        payload = {**IMAGE_SAME_PRODUCT_DECISION, "intent": "definitely_not_valid"}

        with self.assertRaises(ValidationError):
            UnifiedPlanningDecision.model_validate(payload)


class UnifiedPlanningServiceTest(IsolatedAsyncioTestCase):
    def setUp(self):
        clear_hot_query_caches()

    async def test_llm_success_routes_shopping_text_without_fallback(self):
        async def fake_llm(_messages):
            return {
                "intent": "shopping",
                "shopping_intent": "recommend",
                "static_type": "none",
                "confidence": 0.91,
                "normalized_user_need": "推荐一款适合通勤的耳机",
                "search_plan": {
                    "query": "通勤耳机",
                    "category": "数码电子",
                    "subcategory": "耳机",
                    "preferences": ["降噪"],
                    "boost_terms": ["通勤"],
                    "query_expansion_terms": ["通勤蓝牙耳机"],
                    "recall_terms": ["通勤耳机", "降噪"],
                    "retrieval_focus": ["通勤", "降噪", "耳机"],
                    "question_type": "recommendation",
                    "recommendation_limit": 3,
                },
                "execution_plan": {
                    "need_search": True,
                    "search_tool": "search_products",
                    "need_memory_load": False,
                    "memory_mode": "skip",
                    "need_image_understand": False,
                    "image_intent": "none",
                    "need_clarification": False,
                    "clarification_question": None,
                    "next_route": "shopping_text",
                },
            }

        result = await plan_message_with_unified_llm(
            message="推荐一款适合通勤的耳机",
            previous_state={},
            llm_complete_json=fake_llm,
        )

        self.assertEqual("llm_primary", result.source)
        self.assertEqual("shopping", result.decision.intent.value)
        self.assertEqual("shopping_text", result.analysis["execution_plan"]["next_route"])
        self.assertEqual("通勤耳机", result.analysis["query"])
        self.assertEqual("数码电子", result.search_rewrite["category"])
        self.assertEqual("耳机", result.search_rewrite["subcategory"])
        self.assertEqual(["通勤蓝牙耳机"], result.search_rewrite["query_expansion_terms"])
        self.assertEqual(["通勤", "降噪", "耳机"], result.search_rewrite["retrieval_focus"])
        self.assertNotIn("search_stage", result.search_rewrite)
        self.assertNotIn("planning_error", result.analysis)

    async def test_image_same_product_with_attachment_is_forced_to_image_route(self):
        async def fake_llm(_messages):
            return {
                "intent": "general_assistant",
                "shopping_intent": "none",
                "static_type": "none",
                "confidence": 0.5,
                "normalized_user_need": "看看这张图",
                "search_plan": {"query": ""},
                "execution_plan": {
                    "need_search": False,
                    "search_tool": "none",
                    "need_memory_load": False,
                    "memory_mode": "skip",
                    "need_image_understand": False,
                    "image_intent": "none",
                    "need_clarification": False,
                    "clarification_question": None,
                    "next_route": "general",
                },
            }

        result = await plan_message_with_unified_llm(
            message="帮我找图片里的同款",
            previous_state={"image_refs": ["https://example.test/item.jpg"]},
            llm_complete_json=fake_llm,
        )

        plan = result.analysis["execution_plan"]
        self.assertEqual("llm_primary", result.source)
        self.assertEqual("shopping", result.decision.intent.value)
        self.assertEqual("same_product", result.decision.shopping_intent.value)
        self.assertTrue(plan["need_image_understand"])
        self.assertEqual("same_product", plan["image_intent"])
        self.assertEqual("shopping_image", plan["next_route"])

    async def test_same_product_without_image_clarifies_and_skips_image_understand(self):
        async def fake_llm(_messages):
            payload = dict(IMAGE_SAME_PRODUCT_DECISION)
            payload["search_plan"] = dict(IMAGE_SAME_PRODUCT_DECISION["search_plan"])
            payload["execution_plan"] = dict(IMAGE_SAME_PRODUCT_DECISION["execution_plan"])
            return payload

        result = await plan_message_with_unified_llm(
            message="帮我找图片同款",
            previous_state={},
            llm_complete_json=fake_llm,
        )

        plan = result.analysis["execution_plan"]
        self.assertFalse(plan["need_image_understand"])
        self.assertEqual("none", plan["image_intent"])
        self.assertTrue(plan["need_clarification"])
        self.assertEqual("clarify", plan["next_route"])

    async def test_non_shopping_llm_routes_general_without_search(self):
        async def fake_llm(_messages):
            return {
                "intent": "general_assistant",
                "shopping_intent": "none",
                "static_type": "none",
                "confidence": 0.8,
                "normalized_user_need": "解释彩虹为什么出现",
                "search_plan": {"query": ""},
                "execution_plan": {
                    "need_search": False,
                    "search_tool": "none",
                    "need_memory_load": False,
                    "memory_mode": "skip",
                    "need_image_understand": False,
                    "image_intent": "none",
                    "need_clarification": False,
                    "clarification_question": None,
                    "next_route": "general",
                },
            }

        result = await plan_message_with_unified_llm(
            message="彩虹为什么会出现",
            previous_state={},
            llm_complete_json=fake_llm,
        )

        self.assertEqual("general_assistant", result.decision.intent.value)
        self.assertFalse(result.analysis["execution_plan"]["need_search"])
        self.assertFalse(result.analysis["execution_plan"]["need_memory_load"])

    async def test_invalid_llm_enum_uses_deterministic_fallback(self):
        async def fake_llm(_messages):
            return {**IMAGE_SAME_PRODUCT_DECISION, "intent": "bad_intent"}

        result = await plan_message_with_unified_llm(
            message="彩虹为什么会出现",
            previous_state={},
            llm_complete_json=fake_llm,
        )

        self.assertEqual("deterministic_fallback", result.source)
        self.assertEqual("general_assistant", result.decision.intent.value)
        self.assertFalse(result.analysis["execution_plan"]["need_search"])

    async def test_out_of_scope_fallback_does_not_search(self):
        result = deterministic_unified_planning(
            message="帮我写一段 Python 爬虫代码",
            previous_state={},
            fallback_reason="test",
        )

        self.assertEqual("out_of_scope", result.decision.intent.value)
        self.assertEqual("out_of_scope", result.analysis["execution_plan"]["next_route"])
        self.assertFalse(result.analysis["execution_plan"]["need_search"])

    async def test_unknown_fallback_does_not_default_to_shopping(self):
        result = deterministic_unified_planning(
            message="",
            previous_state={},
            fallback_reason="test",
        )

        self.assertEqual("unknown", result.decision.intent.value)
        self.assertEqual("compose", result.analysis["execution_plan"]["next_route"])
        self.assertFalse(result.analysis["execution_plan"]["need_search"])

    async def test_rule_direct_handles_clear_shirt_request_without_llm(self):
        called = False

        async def fake_llm(_messages):
            nonlocal called
            called = True
            raise AssertionError("rule_direct should not call llm")

        result = await plan_message_with_unified_llm(
            message="推荐300元以内适合通勤的衬衫，最好不容易皱",
            previous_state={},
            llm_complete_json=fake_llm,
        )

        plan = result.decision.search_plan
        self.assertFalse(called)
        self.assertEqual("rule_direct", result.source)
        self.assertEqual("rule_direct", result.analysis["route_decision"]["route"])
        self.assertEqual("shopping", result.decision.intent.value)
        self.assertEqual("recommend", result.decision.shopping_intent.value)
        self.assertEqual("衬衫", plan.core_product_type)
        self.assertEqual(300, plan.max_price)
        self.assertIn("通勤", plan.preferences)
        self.assertIn("抗皱", plan.preferences)
        self.assertIn("max_price=300", plan.non_relaxable_constraints)
        self.assertIn("core_product_type:衬衫", plan.non_relaxable_constraints)
        self.assertIn("rule_score_breakdown", result.analysis)
        self.assertIn("hybrid_router_timing", result.timing)

    async def test_rule_direct_or_assisted_extracts_cleanser_exclusions(self):
        async def fake_llm(_messages):
            return {
                "intent": "shopping",
                "shopping_intent": "recommend",
                "static_type": "none",
                "confidence": 0.88,
                "normalized_user_need": "控油 清爽 洗面奶",
                "search_plan": {
                    "query": "控油 清爽 洗面奶",
                    "category": "美妆护肤",
                    "subcategory": "洁面",
                    "preferences": ["控油", "清爽"],
                    "excluded_terms": [],
                    "boost_terms": ["控油"],
                    "query_expansion_terms": ["控油洁面"],
                    "recall_terms": ["洗面奶"],
                    "retrieval_focus": ["控油", "清爽"],
                    "question_type": "recommendation",
                    "core_product_type": "洗面奶",
                    "recommendation_limit": 3,
                },
                "execution_plan": {
                    "need_search": True,
                    "search_tool": "search_products",
                    "need_memory_load": False,
                    "memory_mode": "skip",
                    "need_image_understand": False,
                    "image_intent": "none",
                    "need_clarification": False,
                    "clarification_question": None,
                    "next_route": "shopping_text",
                },
            }

        result = await plan_message_with_unified_llm(
            message="想买控油清爽的洗面奶，不要酒精，适合油皮",
            previous_state={},
            llm_complete_json=fake_llm,
        )

        plan = result.decision.search_plan
        self.assertIn(result.analysis["route_decision"]["route"], {"rule_direct", "rule_assisted_llm"})
        self.assertEqual("洗面奶", plan.core_product_type)
        self.assertEqual("美妆护肤", plan.category)
        self.assertEqual("洁面", plan.subcategory)
        self.assertIn("酒精", plan.excluded_terms)
        self.assertIn("exclude:酒精", plan.negative_constraints)
        self.assertIn("油皮", plan.preferences)

    async def test_rule_assisted_llm_preserves_hard_constraints_and_merges_expansions(self):
        async def fake_llm(_messages):
            return {
                "intent": "shopping",
                "shopping_intent": "recommend",
                "static_type": "none",
                "confidence": 0.9,
                "normalized_user_need": "敏感肌 保湿 面霜",
                "search_plan": {
                    "query": "敏感肌 保湿 面霜",
                    "category": "美妆护肤",
                    "subcategory": "面霜",
                    "preferences": ["保湿"],
                    "excluded_terms": [],
                    "boost_terms": ["保湿"],
                    "query_expansion_terms": ["低刺激", "屏障"],
                    "recall_terms": ["面霜"],
                    "retrieval_focus": ["保湿", "温和"],
                    "question_type": "recommendation",
                    "core_product_type": None,
                    "recommendation_limit": 3,
                },
                "execution_plan": {
                    "need_search": True,
                    "search_tool": "search_products",
                    "need_memory_load": False,
                    "memory_mode": "skip",
                    "need_image_understand": False,
                    "image_intent": "none",
                    "need_clarification": False,
                    "clarification_question": None,
                    "next_route": "shopping_text",
                },
            }

        result = await plan_message_with_unified_llm(
            message="敏感肌能用的保湿面霜，尽量温和一点",
            previous_state={},
            llm_complete_json=fake_llm,
        )

        plan = result.decision.search_plan
        self.assertIn(result.source, {"rule_direct", "rule_assisted_llm"})
        self.assertEqual("面霜", plan.core_product_type)
        self.assertIn("敏感肌", plan.preferences)
        self.assertIn("保湿", plan.preferences)
        self.assertTrue({"温和", "低刺激", "修护", "屏障"}.intersection(plan.query_expansion_terms))
        self.assertIn("core_product_type:面霜", plan.non_relaxable_constraints)

    async def test_vague_gift_request_uses_llm_primary(self):
        async def fake_llm(_messages):
            return {
                "intent": "shopping",
                "shopping_intent": "recommend",
                "static_type": "none",
                "confidence": 0.7,
                "normalized_user_need": "送礼 高级 不太贵",
                "search_plan": {
                    "query": "送礼 高级 不太贵",
                    "preferences": ["送礼", "高级"],
                    "recommendation_limit": 3,
                },
                "execution_plan": {
                    "need_search": False,
                    "search_tool": "none",
                    "need_memory_load": False,
                    "memory_mode": "skip",
                    "need_image_understand": False,
                    "image_intent": "none",
                    "need_clarification": True,
                    "clarification_question": "想送哪一类商品？",
                    "next_route": "clarify",
                },
            }

        result = await plan_message_with_unified_llm(
            message="送女朋友，有没有高级一点但别太贵的",
            previous_state={},
            llm_complete_json=fake_llm,
        )

        self.assertEqual("llm_primary", result.source)
        self.assertTrue(
            {"product_type_missing", "vague_preference"}.intersection(
                result.analysis["route_decision"]["requires_llm_reasons"]
            )
        )

    async def test_context_compare_uses_llm_primary(self):
        async def fake_llm(_messages):
            return {
                "intent": "compare",
                "shopping_intent": "compare",
                "static_type": "none",
                "confidence": 0.8,
                "normalized_user_need": "和上一款比哪个好",
                "search_plan": {"query": "和上一款比哪个好", "recommendation_limit": 3},
                "execution_plan": {
                    "need_search": False,
                    "search_tool": "none",
                    "need_memory_load": False,
                    "memory_mode": "skip",
                    "need_image_understand": False,
                    "image_intent": "none",
                    "need_clarification": False,
                    "clarification_question": None,
                    "next_route": "compare",
                },
            }

        result = await plan_message_with_unified_llm(
            message="和上一款比哪个好？",
            previous_state={"context_items": [{"product_id": "p1"}]},
            llm_complete_json=fake_llm,
        )

        self.assertEqual("llm_primary", result.source)
        self.assertIn("context_reference", result.analysis["route_decision"]["requires_llm_reasons"])
