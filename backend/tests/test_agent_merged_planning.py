from unittest import IsolatedAsyncioTestCase

from app.agent.schemas.intent import RouteIntent
from app.agent.services.unified_planning_service import plan_message_with_unified_llm


class UnifiedPlanningCompatibilityTest(IsolatedAsyncioTestCase):
    async def test_single_llm_payload_builds_router_analysis_and_rewrite(self):
        calls: list[list[dict[str, str]]] = []

        async def fake_llm(messages: list[dict[str, str]]) -> dict:
            calls.append(messages)
            return {
                "intent": "shopping",
                "shopping_intent": "recommend",
                "static_type": "none",
                "confidence": 0.96,
                "normalized_user_need": "推荐通勤衬衫",
                "search_plan": {
                    "query": "通勤衬衫",
                    "raw_category": "衬衫",
                    "category": "衬衫",
                    "max_price": 300,
                    "preferences": ["通勤"],
                    "excluded_terms": ["羊毛"],
                    "boost_terms": ["通勤"],
                    "query_expansion_terms": ["衬衣"],
                    "recall_terms": ["通勤衬衫", "衬衣"],
                    "recommendation_limit": 2,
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
            message="推荐300以内通勤衬衫，不要羊毛",
            previous_state={},
            llm_complete_json=fake_llm,
        )

        self.assertEqual(0, len(calls))
        self.assertEqual("rule_direct", result.source)
        self.assertEqual(RouteIntent.SHOPPING, result.router_decision.intent)
        self.assertEqual("recommend", result.analysis["intent"])
        self.assertEqual("推荐300以内通勤衬衫，不要羊毛", result.search_rewrite["search_query"])
        self.assertEqual(["羊毛"], result.search_rewrite["excluded_terms"])
        self.assertEqual(3, result.analysis["recommendation_limit"])
        self.assertEqual(3, result.search_rewrite["recommendation_limit"])
        self.assertEqual("rule_direct", result.search_rewrite["source"])

    async def test_null_strings_are_sanitized_before_validation(self):
        async def fake_llm(_messages: list[dict[str, str]]) -> dict:
            return {
                "intent": "shopping",
                "shopping_intent": "recommend",
                "static_type": "null",
                "confidence": 0.96,
                "normalized_user_need": "推荐适合通勤的衬衫",
                "search_plan": {
                    "query": "通勤衬衫",
                    "category": "衬衫",
                    "preferences": ["通勤"],
                    "excluded_terms": "null",
                    "boost_terms": ["通勤"],
                    "query_expansion_terms": "null",
                    "recall_terms": "null",
                    "attributes": "null",
                    "hard_constraints": "null",
                    "soft_constraints": "null",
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
                    "clarification_question": "null",
                    "next_route": "shopping_text",
                },
            }

        result = await plan_message_with_unified_llm(
            message="帮我推荐一件适合通勤的耳机",
            previous_state={},
            llm_complete_json=fake_llm,
        )

        self.assertEqual("llm_primary", result.source)
        self.assertEqual(RouteIntent.SHOPPING, result.router_decision.intent)
        self.assertIsNone(result.router_decision.static_type)
        self.assertEqual([], result.search_rewrite["excluded_terms"])
