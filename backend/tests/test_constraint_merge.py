from unittest import TestCase

from app.agent.graph.nodes.constraint import merge_effective_constraints


class ConstraintMergeTest(TestCase):
    def test_current_turn_constraints_override_previous_state_and_clarification(self):
        constraints, conflicts = merge_effective_constraints(
            message="need apparel",
            analysis={
                "query": "current query",
                "category": "服饰运动",
                "brand": "current-brand",
                "max_price": 100,
                "attributes": {"size": "M"},
                "excluded_terms": ["wool"],
                "query_expansion_terms": ["shirt"],
            },
            rewrite={
                "search_query": "rewrite query",
                "category": "美妆护肤",
                "query_expansion_terms": ["tee"],
                "boost_terms": ["summer"],
                "image_refs": ["https://example.test/item.jpg"],
            },
            previous_state={
                "effective_constraints": {
                    "category": "数码电子",
                    "brand": "old-brand",
                    "max_price": 999,
                    "attributes": {"size": "L", "color": "red"},
                    "excluded_terms": ["old-exclude"],
                }
            },
            clarification_filter={"brand": "clarified-brand", "price_max": 200, "attribute.color": "blue"},
        )

        self.assertEqual([], conflicts)
        self.assertEqual("rewrite query", constraints["query"])
        self.assertEqual("服饰运动", constraints["category"])
        self.assertEqual("current-brand", constraints["brand"])
        self.assertEqual(100, constraints["max_price"])
        self.assertEqual({"size": "M"}, constraints["attributes"])
        self.assertEqual({"color": "blue"}, constraints["soft_attributes"])
        self.assertEqual(["wool"], constraints["excluded_terms"])
        self.assertEqual(["shirt", "tee", "blue"], constraints["query_expansion_terms"])
        self.assertEqual(["summer", "blue"], constraints["boost_terms"])
        self.assertEqual(["https://example.test/item.jpg"], constraints["image_refs"])
