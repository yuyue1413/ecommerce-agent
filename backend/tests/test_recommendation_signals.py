from unittest import IsolatedAsyncioTestCase, TestCase

from app.agent.services.context.scope import scope_previous_state_for_message
from app.agent.services.context.signals import (
    build_context_recommendation_signals,
    build_enhanced_search_query,
)
from app.agent.services.context.memory import (
    apply_preferences_to_analysis,
    build_memory_recommendation_signals,
    extract_preference_candidates,
)
from app.agent.services.planning.service import deterministic_unified_planning


class ConstraintScopeTest(TestCase):
    def test_new_recommendation_does_not_inherit_old_clarification_budget(self):
        previous_state = {
            "query": "推荐手机",
            "min_price": None,
            "max_price": 2000,
            "preferences": ["性能"],
            "clarification_answer_summary": "预算2000以内",
            "last_product_cards": [{"product_id": "p1"}],
        }

        scoped = scope_previous_state_for_message(message="推荐几款短袖", previous_state=previous_state)

        self.assertEqual("new_task", scoped["constraint_scope"]["mode"])
        self.assertNotIn("max_price", scoped)
        self.assertNotIn("clarification_answer_summary", scoped)
        self.assertEqual([{"product_id": "p1"}], scoped["last_product_cards"])

    def test_same_recommendation_can_inherit_session_constraints(self):
        previous_state = {"query": "推荐短袖", "max_price": 200, "preferences": ["透气"]}

        scoped = scope_previous_state_for_message(message="再便宜一点的短袖", previous_state=previous_state)

        self.assertEqual("same_task", scoped["constraint_scope"]["mode"])
        self.assertEqual(200, scoped["max_price"])
        self.assertEqual(["透气"], scoped["preferences"])


class MemoryRecommendationSignalsTest(TestCase):
    def test_extracts_excluded_term_skin_type_and_budget(self):
        candidates = extract_preference_candidates("记住我不喜欢酒精，我是油皮，预算2000-4000，推荐洗面奶")

        values = {candidate.key: candidate.value for candidate in candidates}
        self.assertEqual("酒精", values["exclude_term:酒精"]["term"])
        self.assertEqual("油皮", values["skin_type"]["value"])
        self.assertEqual(2000, values["budget_range"]["min_price"])
        self.assertEqual(4000, values["budget_range"]["max_price"])
        self.assertIn("beauty_skincare", values["exclude_term:酒精"]["domain_tags"])

    def test_long_term_memory_becomes_soft_signal_without_overriding_current_constraints(self):
        analysis = {
            "query": "推荐洗面奶",
            "category": "洗面奶",
            "min_price": None,
            "max_price": 300,
            "excluded_terms": [],
            "preferences": [],
        }
        preferences = extract_preference_candidates("记住我不喜欢酒精，我是油皮，预算2000-4000，推荐洗面奶")
        memories = [{"content": "用户上次觉得 A 太贵"}]

        updated = apply_preferences_to_analysis(analysis, preferences, memories)

        self.assertEqual(["酒精"], updated["excluded_terms"])
        self.assertIn("油皮", updated["preferences"])
        self.assertIsNone(updated["min_price"])
        self.assertEqual(300, updated["max_price"])
        memory_signals = updated["recommendation_signals"]["memory"]
        self.assertEqual(["酒精"], memory_signals["constraints"]["soft_excluded_terms"])
        self.assertTrue(memory_signals["constraints"]["avoid_high_price"])


class ContextRecommendationSignalsTest(TestCase):
    def test_hot_weather_adds_clothing_boost_terms(self):
        signals = build_context_recommendation_signals(
            message="推荐几款短袖",
            context_data={
                "get_weather": {"temperature": 32, "humidity": 55, "city": "上海"},
                "get_time": {"iso_utc": "2026-07-01T00:00:00+00:00"},
            },
        )

        context = signals["context"]
        self.assertIn("透气", context["query_boost_terms"])
        self.assertIn("短袖", context["query_boost_terms"])
        self.assertIn("summer", context["tags"])

    def test_dry_north_context_boosts_moisturizing_terms(self):
        signals = build_context_recommendation_signals(
            message="推荐护肤品",
            context_data={
                "get_location": {"city": "北京"},
                "get_weather": {"temperature": 10, "humidity": 25},
            },
        )

        context = signals["context"]
        self.assertIn("补水", context["query_boost_terms"])
        self.assertIn("保湿", context["query_boost_terms"])
        self.assertIn("north_dry_context", context["tags"])

    def test_enhanced_query_uses_memory_and_context_terms(self):
        query = build_enhanced_search_query(
            "推荐洗面奶",
            {
                "memory": {"query_boost_terms": ["控油", "清爽"]},
                "context": {"query_boost_terms": ["补水"]},
            },
        )

        self.assertEqual("推荐洗面奶 控油 清爽 补水", query)


class UnifiedPlanningScopeTest(IsolatedAsyncioTestCase):
    async def test_planning_fallback_does_not_turn_memory_into_hard_filters(self):
        previous_state = {
            "memory": {
                "constraints": {
                    "soft_excluded_terms": ["酒精"],
                    "default_min_price": 2000,
                    "default_max_price": 4000,
                },
                "query_boost_terms": ["控油"],
            }
        }

        result = deterministic_unified_planning(
            message="推荐短袖",
            previous_state=previous_state,
        )
        rewritten = result.search_rewrite

        self.assertEqual("推荐短袖", rewritten["search_query"])
        self.assertEqual([], rewritten["excluded_terms"])
        self.assertIsNone(rewritten["min_price"])
        self.assertIsNone(rewritten["max_price"])
