from unittest import TestCase

from app.agent.services.response_style_service import (
    build_adjusted_inventory_context,
    build_adjusted_inventory_fallback,
)


class ResponseStyleServiceTest(TestCase):
    def test_adjusted_inventory_copy_hides_internal_terms(self):
        metadata = {
            "search_degradation": {
                "dropped_soft_terms": ["清爽", "控油"],
                "final_stage": "drop_soft",
            },
            "fallback_used": True,
        }
        text = build_adjusted_inventory_fallback(
            [{"name": "商品A"}, {"name": "商品B"}],
            metadata,
        )
        context = build_adjusted_inventory_context(metadata)

        for value in [text, context]:
            for forbidden in ["软偏好", "硬约束", "降级", "fallback", "RAG", "向量", "召回", "重排", "Trace"]:
                self.assertNotIn(forbidden, value)
        self.assertIn("商品A", text)
        self.assertIn("完全贴合", text)
