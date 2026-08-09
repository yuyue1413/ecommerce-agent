from unittest import TestCase

from app.agent.services.clarification_service import combine_clarification_answer


class ClarificationServiceTest(TestCase):
    def test_combines_regular_and_custom_answers(self):
        summary = combine_clarification_answer(
            {
                "answers": [
                    {"group_id": "budget", "value": "budget under 2000"},
                    {"group_id": "priority", "custom_value": "camera and battery"},
                ]
            }
        )

        self.assertEqual("budget under 2000; camera and battery", summary)

