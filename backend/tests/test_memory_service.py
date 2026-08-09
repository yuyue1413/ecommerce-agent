from unittest import TestCase
from uuid import uuid4

from app.agent.services.context import memory as memory_service


class MemoryServiceTest(TestCase):
    def test_extracts_explicit_excluded_term_preference(self):
        result = memory_service.extract_preference_candidates("记住我不喜欢酒精")

        self.assertEqual(1, len(result))
        self.assertEqual("exclude_term:酒精", result[0].key)
        self.assertEqual("exclude_term", result[0].value["type"])
        self.assertEqual("酒精", result[0].value["term"])
        self.assertEqual("soft_exclude", result[0].value["constraint_kind"])
        self.assertEqual("explicit", result[0].source)

    def test_applies_user_excluded_terms_only_when_domain_matches(self):
        user_a = uuid4()
        user_b = uuid4()
        preferences_by_user = {
            user_a: [
                memory_service.PreferenceCandidate(
                    key="exclude_term:酒精", value={"type": "exclude_term", "term": "酒精"}
                )
            ],
            user_b: [memory_service.PreferenceCandidate(key="skin_type", value={"type": "skin_type", "value": "油皮"})],
        }

        beauty_analysis = {"category": "洗面奶", "query": "推荐洗面奶", "excluded_terms": [], "preferences": []}
        updated = memory_service.apply_preferences_to_analysis(beauty_analysis, preferences_by_user[user_a])

        self.assertEqual(["酒精"], updated["excluded_terms"])
        self.assertEqual([], beauty_analysis["excluded_terms"])
        self.assertNotIn("酒精", [item.value.get("term") for item in preferences_by_user[user_b]])

        electronics_analysis = {"category": "手机", "query": "推荐手机", "excluded_terms": [], "preferences": []}
        cross_domain = memory_service.apply_preferences_to_analysis(electronics_analysis, preferences_by_user[user_a])

        self.assertEqual([], cross_domain.get("excluded_terms", []))
        self.assertIn("exclude_term:酒精", cross_domain["recommendation_signals"]["memory"]["dropped_keys"])

    def test_ignores_low_value_chitchat_for_long_term_memory(self):
        result = memory_service.extract_preference_candidates("你好")

        self.assertEqual([], result)
