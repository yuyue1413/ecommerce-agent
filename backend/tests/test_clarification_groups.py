import json
from unittest import TestCase

from app.agent.services.clarification_service import build_choice_clarification
from app.modules.chat.sse_event_builder import clarification_event


class ClarificationGroupsTest(TestCase):
    def test_dynamic_groups_from_analysis_are_preserved(self):
        clarification = build_choice_clarification(
            "推荐衣服",
            {
                "category": "衣服",
                "clarification": {"question": "我需要确认场景和风格。"},
                "clarification_groups": [
                    {
                        "id": "scenario",
                        "title": "场景",
                        "options": [
                            {"id": "commute", "label": "通勤", "value": "通勤穿"},
                            {"id": "outdoor", "label": "户外", "value": "户外穿"},
                        ],
                    }
                ],
            },
        )

        self.assertEqual("我需要确认场景和风格。", clarification.question)
        self.assertEqual(["scenario"], [group.id for group in clarification.groups])
        self.assertTrue(any(option.custom for option in clarification.groups[0].options))

    def test_sse_clarification_keeps_legacy_options_and_adds_groups(self):
        clarification = build_choice_clarification("推荐商品", {})
        chunk = clarification_event(
            question=clarification.question,
            options=clarification.legacy_options,
            groups=[group.model_dump(mode="json") for group in clarification.groups],
            allow_custom=True,
        )

        body = json.loads(
            next(line.removeprefix("data:").strip() for line in chunk.splitlines() if line.startswith("data:"))
        )
        data = body["data"]

        self.assertEqual("clarification", body["type"])
        self.assertIn("options", data)
        self.assertIn("groups", data)
        self.assertTrue(data["allow_custom"])
