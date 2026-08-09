from types import SimpleNamespace
from unittest import TestCase

from app.agent.graph.nodes.compose import _cards_from_ranked_products
from app.agent.services.ranking_service import rerank_search_items
from app.agent.services.recommendation_limit_service import (
    DEFAULT_RECOMMENDATION_LIMIT,
    extract_recommendation_limit,
    resolve_recommendation_limit,
    search_limit_for_display,
)


class RecommendationLimitTest(TestCase):
    def test_extracts_explicit_chinese_and_numeric_counts(self):
        self.assertEqual(3, extract_recommendation_limit("推荐三款手机"))
        self.assertEqual(2, extract_recommendation_limit("推荐 2 个眼霜"))
        self.assertEqual(1, extract_recommendation_limit("只要一个就行"))

    def test_ignores_budget_numbers_without_count_unit(self):
        self.assertIsNone(extract_recommendation_limit("推荐300元以内手机"))

    def test_default_display_limit_is_three(self):
        self.assertEqual(DEFAULT_RECOMMENDATION_LIMIT, resolve_recommendation_limit(None))
        self.assertEqual(3, resolve_recommendation_limit(None))
        self.assertEqual(6, search_limit_for_display(3))

    def test_rerank_uses_requested_limit(self):
        items = [_rag_item(index) for index in range(5)]

        ranked = rerank_search_items(
            items=items,
            search_rewrite={"user_need_terms": ["手机"]},
            effective_constraints={"category": "手机"},
            recommendation_signals={},
            limit=3,
        )

        self.assertEqual(3, len(ranked))

    def test_cards_are_truncated_to_display_limit(self):
        cards = _cards_from_ranked_products([_ranked_item(index) for index in range(5)], limit=3)

        self.assertEqual(3, len(cards))


def _rag_item(index: int):
    product = SimpleNamespace(
        id=f"p{index}",
        name=f"手机 {index}",
        category="手机",
        price=1000 + index,
        image_url=None,
        average_rating=None,
        review_count=0,
        my_rating=None,
    )
    evidence = [SimpleNamespace(content="手机 商品画像 推荐", chunk_type="product_profile")]
    return SimpleNamespace(product=product, evidence=evidence, score=1.0 - index * 0.01, metadata={})


def _ranked_item(index: int) -> dict:
    return {
        "product": {
            "id": f"p{index}",
            "name": f"手机 {index}",
            "category": "手机",
            "price": 1000 + index,
            "image_url": None,
        },
        "reason_evidence": ["符合当前手机需求"],
        "metadata": {},
        "evidence": [],
    }
