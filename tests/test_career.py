import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from unimate.career import ROLE_DEFINITIONS, Career
from unimate.knowledge import Knowledge
from unimate.runtime import UniMateError
from unimate.skills import Skills
from unimate.store import Store
from unimate.agent import Agent
from tests.test_app import FakeRuntime, call


class Runtime:
    settings = SimpleNamespace(embedding="test")
    def embed(self, texts):
        return [[1.0] for _ in texts]


class CareerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name))
        self.addCleanup(self.store.db.close)
        self.skills = Skills(self.store, Knowledge(self.store, Runtime()), Runtime())
        self.career = self.skills.career

    def attempt(self, topic, scores):
        with self.store.db:
            for index, (earned, possible) in enumerate(scores, 1):
                self.store.student.append_event("assessment", topic, {
                    "earned": earned, "possible": possible, "objective_percent": 100*earned/possible,
                    "correct": earned/possible >= .8, "date": f"2026-11-{20+index:02d}",
                    "variant": index, "quiz_id": f"{topic}-{index}", "streak": index,
                    "review_due": "2026-11-30"}, "skill")

    def snapshot(self):
        return {r[0]: [tuple(x) for x in self.store.db.execute(f'SELECT * FROM "{r[0]}" ORDER BY rowid')]
                for r in self.store.db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}

    def test_known_unknown_roles_and_mapping(self):
        result = self.career.analyze("Java Developer")
        self.assertEqual(result["role"], "Java Developer")
        self.assertEqual(result["competencies"][0]["id"], "java.types")
        inheritance = next(x for x in result["competencies"] if x["id"] == "java.inheritance")
        self.assertEqual(inheritance["prerequisites"], ["java.types", "java.classes"])
        self.assertIn("not live employer", result["mapping_kind"])
        self.assertEqual(set(ROLE_DEFINITIONS), {"python developer", "java developer", "backend developer",
            "software engineer", "cloud or devops engineer", "systems engineer"})
        with self.assertRaisesRegex(UniMateError, "Supported career roles"):
            self.career.analyze("Astronaut")

    def test_empty_history_is_insufficient_not_missing(self):
        result = self.career.analyze("python")
        self.assertTrue(all(x["state"] == "insufficient_evidence" for x in result["competencies"]))
        self.assertEqual(result["analytics_evidence"]["assessment_count"], 0)
        self.assertIn("not proof", result["interpretation"])

    def test_demonstrated_developing_and_not_yet_demonstrated(self):
        self.attempt("java.types", [(3, 3), (3, 3), (3, 3)])
        self.attempt("java.classes", [(2, 3)])
        self.attempt("java.inheritance", [(0, 3), (1, 3)])
        rows = {x["id"]: x for x in self.career.analyze("java")["competencies"]}
        self.assertEqual(rows["java.types"]["state"], "demonstrated")
        self.assertEqual(rows["java.classes"]["state"], "developing")
        self.assertEqual(rows["java.inheritance"]["state"], "not_yet_demonstrated")
        self.assertEqual(rows["java.polymorphism"]["state"], "insufficient_evidence")

    def test_profile_goals_invalid_input_and_read_only_skill(self):
        self.store.student.update_profile({"preferred_language": "python", "programming_experience": "beginner",
                                           "career_goals": ["Backend developer"], "available_study_hours": 6})
        self.store.student.save_goal({"title": "Backend internship", "category": "career", "cadence": "once",
                                      "target_date": "2027-02-01", "criteria": "Complete a portfolio project"})
        before = self.snapshot()
        result = self.skills.execute("career_gap", {"role": "backend"})
        self.assertEqual(result["profile_evidence"]["available_study_hours"], 6)
        self.assertEqual(result["recorded_career_goals"][0]["title"], "Backend internship")
        self.assertEqual(before, self.snapshot())
        roadmap = self.skills.execute("career_roadmap", {"role": "backend developer"})
        self.assertFalse(roadmap["writes_records"])
        self.assertEqual(roadmap["available_study_hours_per_week"], 6)
        topics = [item["topic"] for stage in roadmap["recommendations"]["stages"] for item in stage["recommendations"]]
        self.assertLess(topics.index("python.values"), topics.index("python.functions"))
        self.assertTrue(roadmap["recommendations"]["projects"])
        self.assertEqual(before, self.snapshot())
        for invalid in ("", None, 7):
            with self.assertRaises(UniMateError):
                self.career.analyze(invalid)

    def test_career_proposal_approval_idempotency_and_schedule(self):
        self.store.student.update_profile({"weekly_availability": [
            {"weekday": "monday", "start": "09:00", "end": "11:00"}], "break_minutes": 10})
        before = self.snapshot()
        with patch.object(self.store.student, "today", return_value=date(2026, 11, 29)):
            proposal = self.skills.execute("career_objective", {
                "role": "java developer", "target_date": "2026-11-30", "estimated_minutes": 30})
            self.assertTrue(proposal["approval_required"])
            self.assertEqual(proposal["practice_task"]["suggested_start"], "09:00")
            self.assertEqual(before, self.snapshot())
            args = {"role": "java developer", "topic": proposal["learning_goal"]["topic"],
                    "target_date": "2026-11-30", "estimated_minutes": 30}
            with self.assertRaisesRegex(UniMateError, "confirmation"):
                self.career.accept_objective(**args, confirmation="yes")
            self.assertEqual(before, self.snapshot())
            accepted = self.career.accept_objective(**args, confirmation=proposal["confirmation"])
            self.assertEqual(accepted["career_goal"]["task_ids"], [accepted["task"]["id"]])
            self.assertEqual(accepted["learning_goal"]["task_ids"], [accepted["task"]["id"]])
            self.assertEqual(accepted["learning_goal"]["parent_id"], accepted["career_goal"]["id"])
            duplicate = self.career.accept_objective(**args, confirmation=proposal["confirmation"])
            self.assertTrue(duplicate["already_created"])
            self.assertEqual(len(self.store.list()), 1)
            self.assertEqual(len(self.store.student.goals()), 2)

    def test_career_approval_rolls_back_and_preserves_existing_records(self):
        self.store.student.update_profile({"weekly_availability": [
            {"weekday": "monday", "start": "09:00", "end": "11:00"}]})
        existing = self.store.add("Existing task", "2026-12-01")
        with patch.object(self.store.student, "today", return_value=date(2026, 11, 29)):
            proposal = self.career.propose_objective("python developer", "2026-11-30", 30)
            args = {"role": "python developer", "topic": proposal["learning_goal"]["topic"],
                    "target_date": "2026-11-30", "estimated_minutes": 30,
                    "confirmation": proposal["confirmation"]}
            self.store.db.execute("""CREATE TRIGGER fail_career_task BEFORE INSERT ON tasks
                WHEN NEW.request_id LIKE 'career-objective:%'
                BEGIN SELECT RAISE(ABORT,'injected career task failure'); END""")
            with self.assertRaises(Exception):
                self.career.accept_objective(**args)
        self.assertEqual(self.store.list(), [existing])
        self.assertFalse(self.store.student.goals())

    def test_career_proposal_rejects_unavailable_date(self):
        self.store.student.update_profile({"weekly_availability": [
            {"weekday": "tuesday", "start": "09:00", "end": "10:00"}]})
        with patch.object(self.store.student, "today", return_value=date(2026, 11, 29)):
            with self.assertRaisesRegex(UniMateError, "outside weekly study availability"):
                self.career.propose_objective("backend", "2026-11-30", 30)

    def test_complete_deterministic_career_result_ignores_model_continuation(self):
        runtime = FakeRuntime()
        skills = Skills(self.store, Knowledge(self.store, runtime), runtime)
        runtime.responses = [{"tool_calls": [call("career_gap", role="java developer", continue_plan=True)]}]
        answer = Agent(skills).ask("Analyze my Java developer skill gaps.")
        self.assertIn('"role": "Java Developer"', answer)
        self.assertNotIn("Remaining action", answer)
        self.assertEqual(len(runtime.requests), 1)


if __name__ == "__main__":
    unittest.main()
