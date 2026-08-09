from unittest import TestCase

from app.agent.services.context.resolution import (
    build_context_items,
    refs_from_text,
    resolve_context_product_ids,
    resolve_single_context_product_id,
)


class ContextResolutionServiceTest(TestCase):
    def test_build_context_items_preserves_display_order(self):
        items = build_context_items(
            [
                {"product_id": "p1", "name": "Waterproof Backpack", "price": 199},
                {"product_id": "p2", "name": "Laptop Backpack", "price": 249},
            ],
            message_id="m1",
        )

        self.assertEqual(1, items[0]["index"])
        self.assertEqual("p1", items[0]["product_id"])
        self.assertEqual("m1", items[0]["message_id"])
        self.assertEqual(2, items[1]["rank"])

    def test_resolves_ordinal_price_and_name_refs(self):
        current_state = {
            "context_items": build_context_items(
                [
                    {"product_id": "p1", "name": "简约防水双肩包", "price": 199},
                    {"product_id": "p2", "name": "轻便防泼水背包", "price": 249},
                    {"product_id": "p3", "name": "大容量电脑背包", "price": 299},
                ]
            )
        }

        self.assertEqual("p2", resolve_single_context_product_id(refs_from_text("把第二个加入购物车"), current_state))
        self.assertEqual("p2", resolve_single_context_product_id(refs_from_text("那个249的加入购物车"), current_state))
        self.assertEqual(
            "p3", resolve_single_context_product_id([{"type": "name", "value": "电脑背包"}], current_state)
        )
        self.assertEqual(
            ["p1", "p3"], resolve_context_product_ids(refs_from_text("对比第一个和第三个"), current_state, limit=2)
        )

    def test_ambiguous_price_does_not_guess(self):
        current_state = {
            "context_items": build_context_items(
                [
                    {"product_id": "p1", "name": "A", "price": 249},
                    {"product_id": "p2", "name": "B", "price": 249},
                ]
            )
        }

        self.assertIsNone(resolve_single_context_product_id(refs_from_text("那个249的加入购物车"), current_state))
