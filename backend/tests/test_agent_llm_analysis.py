from unittest import IsolatedAsyncioTestCase, TestCase

from app.agent.services.clarification_service import build_choice_clarification
from app.agent.services.memory_apply_service import extract_preference_candidates
from app.agent.services.unified_planning_service import plan_message_with_unified_llm


class UnifiedPlanningAnalysisTest(IsolatedAsyncioTestCase):
    async def test_vague_phone_uses_unified_clarification_plan(self):
        async def fake_llm(_messages):
            return {
                "intent": "shopping",
                "shopping_intent": "recommend",
                "confidence": 0.92,
                "normalized_user_need": "推荐手机",
                "search_plan": {"query": "手机", "category": "手机"},
                "execution_plan": {
                    "need_search": False,
                    "search_tool": "none",
                    "need_clarification": True,
                    "clarification_question": "我需要先确认预算和使用重点。",
                    "next_route": "clarify",
                },
            }

        result = await plan_message_with_unified_llm(message="推荐手机", previous_state={}, llm_complete_json=fake_llm)
        clarification = build_choice_clarification("推荐手机", result.analysis)

        self.assertEqual("rule_assisted_llm", result.source)
        self.assertEqual("clarify", result.analysis["intent"])
        self.assertIn("预算", result.analysis["clarification"]["question"])
        self.assertTrue(clarification.groups)

    async def test_specific_request_goes_to_recommend(self):
        async def fake_llm(_messages):
            return {
                "intent": "shopping",
                "shopping_intent": "recommend",
                "confidence": 0.95,
                "normalized_user_need": "300元以内通勤衬衫",
                "search_plan": {
                    "query": "300元以内通勤衬衫",
                    "category": "衬衫",
                    "max_price": 300,
                    "preferences": ["通勤"],
                    "recommendation_limit": 2,
                },
                "execution_plan": {
                    "need_search": True,
                    "search_tool": "search_products",
                    "need_clarification": False,
                    "next_route": "shopping_text",
                },
            }

        result = await plan_message_with_unified_llm(
            message="推荐300元以内通勤衬衫",
            previous_state={},
            llm_complete_json=fake_llm,
        )

        self.assertEqual("recommend", result.analysis["intent"])
        self.assertEqual(300, result.analysis["max_price"])
        self.assertEqual(3, result.analysis["recommendation_limit"])
        self.assertEqual("search_products", result.analysis["tool_intent"])


class PreferenceCandidateConversionTest(TestCase):
    def test_preference_candidate_is_slots_dataclass_without_dict(self):
        candidate = extract_preference_candidates("记住我不喜欢酒精")[0]

        self.assertFalse(hasattr(candidate, "__dict__"))
