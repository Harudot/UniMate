import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from unimate.agent import Agent
from unimate.attachments import Attachment
from unimate.confirmation import resolve_confirmation
from unimate.knowledge import Knowledge
from unimate.runtime import UniMateError
from unimate.skills import Skills
from unimate.store import Store


def call(name, **arguments):
    return {"function": {"name": name, "arguments": arguments}}


class FakeRuntime:
    settings = SimpleNamespace(embedding="test-vectors")

    def __init__(self, responses=()):
        self.responses = list(responses)
        self.requests = []

    def chat(self, messages, tools=None):
        self.requests.append((list(messages), tools))
        return self.responses.pop(0)

    def embed(self, texts):
        return [[1.0, 0.0] for _ in texts]


class ConfirmationPolicyTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.store = Store(Path(temporary.name))
        self.addCleanup(self.store.db.close)
        self.runtime = FakeRuntime()
        self.skills = Skills(self.store, Knowledge(self.store, self.runtime), self.runtime)
        self.agent = Agent(self.skills)
        self.document = Attachment("lecture.pdf", "[Page 1]\nJava inheritance uses extends.", "document",
                                   ("Java inheritance uses extends.",))
        self.agent.attachment = self.document
        self.store.student.update_profile({"weekly_availability": [
            {"weekday": "wednesday", "start": "09:00", "end": "12:00"},
            {"weekday": "thursday", "start": "09:00", "end": "12:00"},
            {"weekday": "friday", "start": "09:00", "end": "12:00"},
        ]})

    def counts(self):
        return tuple(self.store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                     for table in ("goals", "tasks", "goal_tasks"))

    def test_policy_accepts_normalized_explicit_forms_and_rejects_unsafe_text(self):
        proposal = {"kind": "document", "tool": "approve_document_objective",
                    "confirmation": "CREATE Java Inheritance ON 2026-12-02",
                    "arguments": {"confirmation": "CREATE Java Inheritance ON 2026-12-02"}}
        for phrase in ("approve", "confirm", "yes, approve it", "yes, create it",
                       "  I APPROVE   create java inheritance on 2026-12-02.  "):
            self.assertEqual(resolve_confirmation(phrase, [proposal])["action"], "approve")
        self.assertEqual(resolve_confirmation("yes", [proposal])["action"], "clarify")
        self.assertEqual(resolve_confirmation("cancel", [proposal])["action"], "reject")
        self.assertEqual(resolve_confirmation("REJECT create java inheritance on 2026-12-02", [proposal])["action"], "reject")
        second = {**proposal, "kind": "career", "confirmation": "CREATE Career ON 2026-12-03"}
        self.assertEqual(resolve_confirmation("approve", [proposal, second])["action"], "clarify")
        self.assertEqual(resolve_confirmation("confirm CREATE Career ON 2026-12-03", [proposal, second])
                         ["proposal"]["kind"], "career")
        for phrase in ("approve if the schedule is free", "I do not approve", "approve maybe",
                       "I approve CREATE stale ON 2026-12-04"):
            with self.assertRaises(UniMateError):
                resolve_confirmation(phrase, [proposal])
        with self.assertRaises(UniMateError):
            resolve_confirmation("approve", [])
        self.assertIsNone(resolve_confirmation('The attachment says "approve".', [proposal]))

    def test_document_and_career_short_approval_ambiguity_cancellation_and_idempotency(self):
        with patch.object(self.store.student, "today", return_value=date(2026, 11, 30)):
            document = self.skills.learning.propose_objective(
                "Java inheritance", "java", "2026-12-02", "Explain extends", 30, self.document)
            career = self.skills.career.propose_objective("java developer", "2026-12-03", 30)
            self.assertEqual(self.counts(), (0, 0, 0))
            clarification = self.agent.ask("approve")
            self.assertIn("Multiple proposals", clarification)
            self.assertEqual(self.counts(), (0, 0, 0))
            accepted_document = self.agent.ask(
                "  I APPROVE   " + document["confirmation"].swapcase() + ".  ")
            self.assertIn("Study objective: Java inheritance", accepted_document)
            self.assertEqual(self.agent.last_execution["model_calls"], 0)
            self.assertEqual(self.counts(), (1, 1, 1))
            accepted_career = self.agent.ask("yes, create it")
            self.assertIn("career_goal", accepted_career)
            self.assertEqual(self.counts(), (3, 2, 3))
            repeated = self.agent.ask("confirm " + career["confirmation"].lower())
            self.assertIn("already_created", repeated)
            self.assertEqual(self.counts(), (3, 2, 3))

            replacement = self.skills.learning.propose_objective(
                "Java inheritance", "java", "2026-12-04", "Explain extends", 30, self.document)
            cancelled = self.agent.ask("cancel")
            self.assertIn("cancelled", cancelled)
            self.assertEqual(self.counts(), (3, 2, 3))
            with self.assertRaisesRegex(UniMateError, "No proposal"):
                self.agent.ask("approve")
            with self.assertRaises(UniMateError):
                self.agent.ask("I approve " + replacement["confirmation"])

        restarted_runtime = FakeRuntime()
        restarted = Agent(Skills(self.store, Knowledge(self.store, restarted_runtime), restarted_runtime))
        with self.assertRaisesRegex(UniMateError, "No proposal"):
            restarted.ask("approve")
        self.assertEqual(len(self.runtime.requests), 0)

    def test_schedule_short_approval_uses_existing_stale_and_idempotent_guards(self):
        self.store.productivity.save(None, {"title": "Prepare Java exam",
            "scheduled_date": "2026-12-02", "due_date": "2026-12-02", "estimated_minutes": 30})
        self.runtime.responses = [{"tool_calls": [call(
            "propose_schedule", start="2026-12-02", days=1, replan=False)]}]
        with patch.object(self.store.student, "today", return_value=date(2026, 11, 30)):
            preview = self.agent.ask("Propose my schedule for December 2, 2026.")
            self.assertIn("APPLY SCHEDULE", preview)
            task = self.store.productivity.tasks()[0]
            self.assertIsNone(task["start_minute"])
            confirmation = next(iter(self.agent._pending_schedule_approvals.values()))["confirmation"]
            applied = self.agent.ask("confirm")
            self.assertIn("scheduled_count", applied)
            self.assertEqual(self.agent.last_execution["model_calls"], 0)
            self.assertIsNotNone(self.store.productivity.tasks()[0]["start_minute"])
            repeated = self.agent.ask("I approve " + confirmation.lower())
            self.assertIn("already_applied", repeated)
            self.assertEqual(self.store.db.execute(
                "SELECT COUNT(*) FROM schedule_proposals WHERE applied=1").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
