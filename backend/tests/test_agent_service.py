from unittest import TestCase

from app.agent.services.response_service import (
    analyze_user_message,
    build_compare_table,
    resolve_cart_add_product,
    resolve_compare_products,
)


class AgentServiceTest(TestCase):
    def test_ambiguous_phone_recommendation_requests_clarification(self):
        analysis = analyze_user_message("推荐手机")

        self.assertEqual("clarify", analysis["intent"])
        self.assertIn("预算", analysis["clarification"]["question"])
        self.assertIn("拍照", analysis["clarification"]["options"])

    def test_negative_condition_extracts_excluded_terms(self):
        analysis = analyze_user_message("不要含酒精的")

        self.assertEqual("filter", analysis["intent"])
        self.assertEqual(["酒精"], analysis["excluded_terms"])

    def test_compare_ranks_resolve_from_recent_product_cards(self):
        analysis = analyze_user_message(
            "对比第1个和第2个",
            previous_state={
                "last_product_cards": [
                    {"product_id": "p1", "name": "商品A"},
                    {"product_id": "p2", "name": "商品B"},
                ],
            },
        )

        self.assertEqual("compare", analysis["intent"])
        products = resolve_compare_products(analysis["compare_refs"], analysis["current_state"])
        self.assertEqual(["p1", "p2"], products)

    def test_cart_add_rank_resolves_from_recent_product_cards(self):
        analysis = analyze_user_message(
            "把第一款加入购物车",
            previous_state={
                "last_product_cards": [
                    {"product_id": "p1", "name": "商品A"},
                    {"product_id": "p2", "name": "商品B"},
                ],
            },
        )

        self.assertEqual("cart_add", analysis["intent"])
        self.assertEqual("p1", resolve_cart_add_product(analysis["cart_refs"], analysis["current_state"]))

    def test_cart_add_this_resolves_latest_recent_product_card(self):
        analysis = analyze_user_message(
            "这个加购",
            previous_state={
                "last_product_cards": [
                    {"product_id": "p1", "name": "商品A"},
                ],
            },
        )

        self.assertEqual("cart_add", analysis["intent"])
        self.assertEqual("p1", resolve_cart_add_product(analysis["cart_refs"], analysis["current_state"]))

    def test_cart_add_without_recent_product_requires_clarification(self):
        analysis = analyze_user_message("把这个加入购物车")

        self.assertEqual("cart_add", analysis["intent"])
        self.assertIsNone(resolve_cart_add_product(analysis["cart_refs"], analysis["current_state"]))

    def test_compare_table_uses_unknown_for_missing_fields(self):
        table = build_compare_table(
            [
                {"id": "p1", "name": "商品A", "price": 199, "brand": "品牌A", "description": None},
                {"id": "p2", "name": "商品B", "price": 249, "brand": None, "description": "续航强"},
            ]
        )

        self.assertEqual(["维度", "商品A", "商品B"], table.columns)
        self.assertIn(["品牌", "品牌A", "未提供"], table.rows)
        self.assertIn("商品A", table.conclusion)

    def test_follow_up_preserves_previous_constraints_when_not_replaced(self):
        analysis = analyze_user_message(
            "拍照",
            previous_state={
                "max_price": "3000",
                "excluded_terms": ["酒精"],
                "preferences": ["性价比"],
            },
        )

        self.assertEqual("3000", str(analysis["current_state"]["max_price"]))
        self.assertEqual(["酒精"], analysis["current_state"]["excluded_terms"])
        self.assertEqual(["性价比", "拍照"], analysis["current_state"]["preferences"])
