from unittest import IsolatedAsyncioTestCase, TestCase

from app.agent.services.recommendation.feature_applicability import clean_feature_applicability
from app.agent.services.context.memory import build_memory_recommendation_signals, extract_preference_candidates


class FeatureApplicabilityExtractionTest(TestCase):
    def test_preference_candidates_inherit_message_domain(self):
        candidates = extract_preference_candidates("推荐手机，预算2000-4000，我不喜欢V领衣服")
        values = {candidate.key: candidate.value for candidate in candidates}

        self.assertIn("domain_tags", values["budget_range"])
        self.assertIn("electronics", values["budget_range"]["domain_tags"])
        self.assertIn("domain_tags", values["exclude_term:V领衣服"])


class FeatureApplicabilityCleanupTest(IsolatedAsyncioTestCase):
    async def test_cross_domain_soft_terms_are_removed_for_electronics(self):
        cleaned = await clean_feature_applicability(
            target_category="手机",
            search_query="手机",
            hard_constraints={"max_price": 4000, "excluded_terms": []},
            memory_signals={"query_boost_terms": ["清爽", "控油"], "dropped_terms": []},
            context_signals={"query_boost_terms": ["透气"], "dropped_terms": []},
            llm_complete_json=None,
        )

        self.assertEqual("手机", cleaned["search_query"])
        self.assertEqual([], cleaned["soft_boosts"])
        self.assertIn("清爽", cleaned["discarded_features"])
        self.assertIn("透气", cleaned["discarded_features"])

    async def test_same_domain_soft_terms_can_survive_for_beauty(self):
        cleaned = await clean_feature_applicability(
            target_category="眼霜",
            search_query="眼霜",
            hard_constraints={"max_price": 500, "excluded_terms": []},
            memory_signals={"query_boost_terms": ["清爽", "控油"], "dropped_terms": []},
            context_signals={"query_boost_terms": ["补水"], "dropped_terms": []},
            llm_complete_json=None,
        )

        self.assertEqual("眼霜", cleaned["search_query"])
        self.assertIn("清爽", cleaned["soft_boosts"])
        self.assertIn("控油", cleaned["soft_boosts"])

    async def test_llm_skill_result_is_normalized(self):
        async def fake_llm(_messages):
            return {
                "search_query": "手机",
                "hard_constraints": ["max_price=4000"],
                "soft_boosts": [],
                "discarded_features": ["油皮", "V领衣服", "透气"],
                "reasoning": "手机主要看配置、预算和性能，肤质与衣领偏好不适用。",
            }

        cleaned = await clean_feature_applicability(
            target_category="手机",
            search_query="手机 清爽 控油 透气",
            hard_constraints={"max_price": 4000, "excluded_terms": []},
            memory_signals={"query_boost_terms": ["控油"], "dropped_terms": ["V领衣服"]},
            context_signals={"query_boost_terms": ["透气"], "dropped_terms": []},
            llm_complete_json=fake_llm,
        )

        self.assertEqual("手机", cleaned["search_query"])
        self.assertEqual(["max_price=4000"], cleaned["hard_constraints"])
        self.assertEqual([], cleaned["soft_boosts"])
        self.assertIn("V领衣服", cleaned["discarded_features"])
        self.assertEqual("llm", cleaned["source"])


class MemorySignalIsolationTest(TestCase):
    def test_memory_signals_do_not_apply_cross_domain_preferences(self):
        analysis = {"query": "推荐几款手机", "category": "手机", "preferences": [], "excluded_terms": []}
        preferences = [
            {"key": "skin_type", "value": {"type": "skin_type", "value": "油皮", "domain_tags": ["beauty_skincare"]}},
            {
                "key": "budget_range",
                "value": {"type": "budget_range", "min_price": 2000, "max_price": 4000, "domain_tags": ["electronics"]},
            },
        ]

        signals = build_memory_recommendation_signals(analysis, preferences, memories=[])

        self.assertEqual("electronics", signals["domain"])
        self.assertEqual(4000, signals["constraints"]["default_max_price"])
        self.assertNotIn("油皮", signals["constraints"]["preferences"])
        self.assertIn("skin_type", signals["dropped_keys"])
