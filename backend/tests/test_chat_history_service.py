from datetime import datetime, timezone
from unittest import TestCase

from app.modules.chat.history_service import build_chat_history_detail, build_chat_history_items


class ChatHistoryServiceTest(TestCase):
    def test_history_detail_restores_structured_chat_items(self):
        session = {
            "id": "11111111-1111-1111-1111-111111111111",
            "title": None,
            "created_at": datetime(2026, 5, 28, 9, 0, 0, tzinfo=timezone.utc),
            "updated_at": datetime(2026, 5, 28, 9, 1, 0, tzinfo=timezone.utc),
            "last_message_at": datetime(2026, 5, 28, 9, 1, 0, tzinfo=timezone.utc),
        }
        messages = [
            {
                "id": "m_user",
                "role": "user",
                "content": "推荐手机",
                "structured_data": {},
                "created_at": datetime(2026, 5, 28, 9, 0, 0, tzinfo=timezone.utc),
            },
            {
                "id": "m_assistant",
                "role": "assistant",
                "content": "你更看重什么？",
                "structured_data": {
                    "clarification": {
                        "question": "你更看重拍照、续航还是性价比？",
                        "options": ["拍照", "续航"],
                    },
                    "product_cards": [
                        {
                            "product_id": "p1",
                            "name": "商品A",
                            "price": 199,
                            "image_url": None,
                            "reason": "预算内",
                        }
                    ],
                    "trace_id": "tr_demo",
                },
                "created_at": datetime(2026, 5, 28, 9, 1, 0, tzinfo=timezone.utc),
            },
        ]

        detail = build_chat_history_detail(session=session, messages=messages)

        self.assertEqual("11111111-1111-1111-1111-111111111111", detail.session_id)
        self.assertEqual("推荐手机", detail.title)
        self.assertEqual(["message", "message", "product_cards", "clarification"], [item.type for item in detail.items])
        self.assertEqual("tr_demo", detail.items[1].trace_id)
        self.assertEqual("商品A", detail.items[2].cards[0].name)
        self.assertEqual(["拍照", "续航"], detail.items[3].options)

    def test_history_items_restore_compare_table(self):
        items = build_chat_history_items(
            [
                {
                    "id": "m1",
                    "role": "assistant",
                    "content": "我整理了对比。",
                    "structured_data": {
                        "compare_table": {
                            "columns": ["维度", "A", "B"],
                            "rows": [["价格", "199", "249"]],
                            "conclusion": "看预算选 A。",
                        }
                    },
                    "created_at": datetime(2026, 5, 28, 9, 1, 0, tzinfo=timezone.utc),
                }
            ]
        )

        self.assertEqual(["message", "compare_table"], [item.type for item in items])
        self.assertEqual("看预算选 A。", items[1].conclusion)
