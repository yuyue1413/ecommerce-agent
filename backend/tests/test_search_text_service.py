from unittest import TestCase

from app.agent.services.environment_context_service import should_use_environment_context
from app.agent.services.response_service import build_llm_messages
from app.agent.services.search_text_service import boost_is_related, clean_need_text, is_useful_need_term
from app.agent.services.unified_planning_prompt import unified_planning_messages
from app.agent.services.skill_loader import (
    CUSTOMER_SERVICE_STYLE_SKILL_PROMPT,
    PRODUCT_RECOMMENDATION_FACT_GUARD_PROMPT,
)


class SearchTextServiceTest(TestCase):
    def test_clean_need_text_keeps_current_product_need(self):
        self.assertEqual("眼霜", clean_need_text("推荐几款眼霜"))
        self.assertEqual("通勤衬衫", clean_need_text("推荐 300 元以内通勤衬衫"))

    def test_boost_terms_must_match_current_category(self):
        self.assertTrue(boost_is_related("眼霜", "控油"))
        self.assertTrue(boost_is_related("短袖", "透气"))
        self.assertFalse(boost_is_related("手机", "控油"))
        self.assertFalse(boost_is_related("眼霜", "V领"))

    def test_generic_terms_are_not_enough_as_user_need(self):
        self.assertFalse(is_useful_need_term("商品"))
        self.assertFalse(is_useful_need_term("推荐"))
        self.assertTrue(is_useful_need_term("洗面奶"))

    def test_llm_business_prompts_keep_key_principles(self):
        planning_prompt = unified_planning_messages(message="推荐手机", previous_state={})[0]["content"]
        self.assertIn("当前用户消息优先", planning_prompt)
        self.assertIn("不得编造商品", planning_prompt)
        self.assertIn("候选商品 JSON", PRODUCT_RECOMMENDATION_FACT_GUARD_PROMPT)
        self.assertIn("120-180 字", CUSTOMER_SERVICE_STYLE_SKILL_PROMPT)
        self.assertIn("不暴露内部技术词", CUSTOMER_SERVICE_STYLE_SKILL_PROMPT)

    def test_product_reply_messages_reuse_skill_prompts(self):
        messages = build_llm_messages(
            user_message="推荐几款眼霜",
            intent="shopping_intent",
            product_cards=[],
            rag_items=[],
        )

        system_contents = [item["content"] for item in messages if item["role"] == "system"]
        self.assertIn(PRODUCT_RECOMMENDATION_FACT_GUARD_PROMPT, system_contents)
        self.assertIn(CUSTOMER_SERVICE_STYLE_SKILL_PROMPT, system_contents)
        self.assertIn("120-180 字", messages[-1]["content"])

    def test_environment_context_decision_respects_rewrite_flag(self):
        self.assertFalse(
            should_use_environment_context(
                message="推荐几款手机",
                analysis={"query": "手机", "category": "手机"},
                search_rewrite={"needs_context": False},
            )
        )
        self.assertTrue(
            should_use_environment_context(
                message="推荐防晒",
                analysis={"query": "防晒", "category": "防晒"},
                search_rewrite={"needs_context": True},
            )
        )
