"""LLM judge (H4) and recommendation writer (H3) with a fake model."""
import json
import unittest

from app.services.outcome_checker.llm_judge import judge_agreement, judge_task
from app.services.recommendation_writer.writer import write_recommendation
from app.services.llm.structured import StructuredOutputError


def fake(*replies):
    calls = []

    def model(prompt, images):
        calls.append(prompt)
        return replies[len(calls) - 1]
    model.calls = calls
    return model


FINDING = {"finding_id": "detector-abc", "category": "usability", "page": "/student", "element": "#share",
           "evidence": {"issue_type": "missing_feedback", "text": "Share"}}


class Recommend(unittest.TestCase):
    def test_valid_reply(self):
        reply = json.dumps({"finding_id": "detector-abc", "change": "Show a 'Link copied' message after clicking Share",
                            "rationale": "Clicking Share gives no visible feedback today."})
        rec = write_recommendation(FINDING, fake(f"```json\n{reply}\n```"))
        self.assertIn("Link copied", rec.change)

    def test_code_reply_is_rejected_then_retried(self):
        bad = json.dumps({"finding_id": "detector-abc", "change": "Add <div class='toast'> in the template",
                          "rationale": "Users need feedback after the click."})
        good = json.dumps({"finding_id": "detector-abc", "change": "Show a short 'Copied' note beside the button",
                           "rationale": "Users need feedback after the click."})
        model = fake(bad, good)
        self.assertIn("Copied", write_recommendation(FINDING, model).change)
        self.assertIn("contains code", model.calls[1])

    def test_plain_words_are_not_code(self):
        reply = json.dumps({"finding_id": "detector-abc", "change": "Show a 'Function unavailable' note beside Share",
                            "rationale": "Users need to know why nothing happened."})
        self.assertIn("Function", write_recommendation(FINDING, fake(reply)).change)

    def test_two_bad_replies_fail(self):
        model = fake("not json", "{}")
        with self.assertRaises(StructuredOutputError):
            write_recommendation(FINDING, model)
        self.assertIn("finding_id", model.calls[1])  # retry names the failing field


class Judge(unittest.TestCase):
    TASK = {"description": "Post an announcement", "expected_outcome": {"type": "text", "value": "Exam room"}}
    TRACE = [{"step": 1, "action": "click", "target_id": "e4", "reasoning": "open form"},
             {"step": 2, "action": "finish", "target_id": None, "reasoning": "done"}]

    def test_verdict_is_judge_based(self):
        v = judge_task(self.TASK, self.TRACE, [b"png"], fake(json.dumps(
            {"success": True, "reason": "Final screen lists 'Exam room'.", "evidence_step": 2, "judge_based": False})))
        self.assertTrue(v.success and v.judge_based)

    def test_unknown_evidence_step_retried(self):
        model = fake(json.dumps({"success": True, "reason": "Looks posted to me.", "evidence_step": 9}),
                     json.dumps({"success": False, "reason": "Outcome text is not visible.", "evidence_step": None}))
        self.assertFalse(judge_task(self.TASK, self.TRACE, [], model).success)

    def test_agreement(self):
        r = judge_agreement([True, True, False, False], [True, False, False, False])
        self.assertEqual(r["accuracy"], 0.75)
        self.assertAlmostEqual(r["kappa"], 0.5)


if __name__ == "__main__":
    unittest.main()
