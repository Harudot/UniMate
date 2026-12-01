import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from unimate.agent import Agent
from unimate.knowledge import Knowledge
from unimate.planning import ExecutionLimits
from unimate.runtime import UniMateError
from unimate.skills import Skills
from unimate.store import Store


def call(name, **arguments):
    return {"function": {"name": name, "arguments": arguments}}


class FakeRuntime:
    settings = SimpleNamespace(embedding="test-vectors")

    def __init__(self):
        self.responses = []
        self.requests = []

    def chat(self, messages, tools=None):
        self.requests.append((list(messages), tools))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def embed(self, texts):
        return [[1.0, 0.0] for _ in texts]


class BoundedExecutionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Store(Path(temp.name))
        self.addCleanup(self.store.db.close)
        self.runtime = FakeRuntime()
        self.skills = Skills(self.store, Knowledge(self.store, self.runtime), self.runtime)

    def test_success_observation_is_available_to_follow_up(self):
        self.store.add("Read Java", "2026-11-29")
        self.runtime.responses = [
            {"tool_calls": [call("list_tasks", continue_plan=True, step_id="tasks")]},
            {"tool_calls": [call("student_summary", step_id="summary", depends_on=["tasks"])]},
        ]
        agent = Agent(self.skills)
        answer = agent.ask("Show my tasks and then show my recorded student summary.")
        observation = next(message["content"] for message in self.runtime.requests[1][0]
                           if message.get("role") == "tool")
        self.assertIn("Read Java", observation)
        self.assertIn('"status": "completed"', observation)
        self.assertIn("Read Java", answer)
        self.assertEqual([step["status"] for step in agent.last_plan], ["completed", "completed"])
        self.assertEqual(agent.last_execution["status"], "success")

    def test_execution_limit_configuration_is_bounded(self):
        limits = ExecutionLimits.load(retries=2, replans=3, timeout_seconds=15)
        self.assertEqual((limits.retries, limits.replans, limits.timeout_seconds), (2, 3, 15.0))
        for values in ((4, 1, 15), (1, 5, 15), (1, 1, 901)):
            with self.subTest(values=values):
                with self.assertRaises(UniMateError):
                    ExecutionLimits.load(*values)

    def test_transient_failure_retries_then_replans_from_observation(self):
        day = self.store.student.today().isoformat()
        self.runtime.responses = [
            {"tool_calls": [call("list_tasks", step_id="first")]},
            {"tool_calls": [call("list_tasks", scheduled_date=day, step_id="replacement")]},
        ]
        original = self.skills.execute
        failures = {"count": 0}

        def flaky(name, args, *rest):
            if name == "list_tasks" and not args and failures["count"] < 2:
                failures["count"] += 1
                raise sqlite3.OperationalError("database is locked")
            return original(name, args, *rest)

        agent = Agent(self.skills, retry_limit=1, replan_limit=1)
        with patch.object(self.skills, "execute", side_effect=flaky):
            answer = agent.ask("Show my tasks")
        failure_observation = next(message["content"] for message in self.runtime.requests[1][0]
                                   if message.get("role") == "tool")
        self.assertIn("database is locked", failure_observation)
        self.assertIn("No matching tasks", answer)
        self.assertEqual([step["status"] for step in agent.last_plan], ["failed", "completed"])
        self.assertEqual((agent.last_execution["retries"], agent.last_execution["replans"]), (1, 1))
        self.assertEqual(agent.last_execution["status"], "partial")

    def test_failed_dependency_blocks_dependent_action(self):
        self.runtime.responses = [{"tool_calls": [
            call("list_tasks", step_id="source"),
            call("student_summary", step_id="dependent", depends_on=["source"]),
        ]}]
        agent = Agent(self.skills, retry_limit=0, replan_limit=0)
        original = self.skills.execute

        def fail_source(name, args, *rest):
            if name == "list_tasks":
                raise UniMateError("permanent task read failure")
            return original(name, args, *rest)

        with patch.object(self.skills, "execute", side_effect=fail_source):
            with self.assertRaisesRegex(UniMateError, "permanent task read failure"):
                agent.ask("Show my tasks and then show my recorded student summary.")
        self.assertEqual([step["status"] for step in agent.last_plan], ["failed", "blocked"])
        self.assertEqual(agent.last_execution["status"], "failed")

    def test_replan_cannot_run_an_action_dependent_on_failed_step(self):
        self.runtime.responses = [
            {"tool_calls": [call("list_tasks", step_id="source")]},
            {"tool_calls": [call("student_summary", step_id="dependent", depends_on=["source"])]},
        ]
        agent = Agent(self.skills, retry_limit=0, replan_limit=1)
        with patch.object(self.skills, "execute", side_effect=sqlite3.OperationalError("database is locked")):
            answer = agent.ask("Show my tasks")
        self.assertIn("was blocked", answer)
        self.assertEqual([step["status"] for step in agent.last_plan], ["failed", "blocked"])

    def test_timeout_stops_remaining_actions_without_hiding_completed_work(self):
        self.runtime.responses = [{"tool_calls": [call("list_tasks")]}]
        agent = Agent(self.skills, execution_timeout=1)
        with patch("unimate.agent.monotonic", side_effect=[0, 0, 0, 0, 2, 2]):
            answer = agent.ask("Show my tasks")
        self.assertIn("No matching tasks", answer)
        self.assertIn("time limit reached", answer)
        self.assertEqual(agent.last_plan[0]["status"], "completed")
        self.assertTrue(agent.last_execution["timed_out"])
        self.assertEqual(agent.last_execution["status"], "partial")

    def test_retry_exhaustion_records_attempts_and_actual_failure(self):
        self.runtime.responses = [{"tool_calls": [call("list_tasks")]}]
        agent = Agent(self.skills, retry_limit=1, replan_limit=0)
        with patch.object(self.skills, "execute", side_effect=sqlite3.OperationalError("database is locked")):
            with self.assertRaisesRegex(sqlite3.OperationalError, "locked"):
                agent.ask("Show my tasks")
        self.assertEqual(agent.last_plan[0]["attempts"], 2)
        self.assertEqual(agent.last_plan[0]["status"], "failed")
        self.assertEqual(agent.last_execution["retries"], 1)
        self.assertIn("locked", agent.last_execution["error"])

    def test_partial_completion_reports_failure(self):
        self.runtime.responses = [{"tool_calls": [call("list_tasks"), call("student_summary")]}]
        agent = Agent(self.skills, retry_limit=0, replan_limit=0)
        original = self.skills.execute

        def second_fails(name, args, *rest):
            if name == "student_summary":
                raise UniMateError("summary unavailable")
            return original(name, args, *rest)

        with patch.object(self.skills, "execute", side_effect=second_fails):
            answer = agent.ask("Show my tasks and then show my recorded student summary.")
        self.assertIn("No matching tasks", answer)
        self.assertIn("Remaining action could not finish: summary unavailable", answer)
        self.assertEqual([step["status"] for step in agent.last_plan], ["completed", "failed"])
        self.assertEqual(agent.last_execution["status"], "partial")

    def test_terminal_success_and_confirmation_do_not_make_extra_model_calls(self):
        self.runtime.responses = [{"tool_calls": [call("career_gap", role="java developer", continue_plan=True)]}]
        agent = Agent(self.skills)
        agent.ask("Analyze my Java developer skill gaps.")
        self.assertEqual(len(self.runtime.requests), 1)

        self.runtime.responses = [{"tool_calls": [call(
            "career_objective", role="java developer", target_date="2026-12-01",
            estimated_minutes=30, continue_plan=True)]}]
        with patch.object(self.skills, "execute", return_value={
                "approval_required": True, "confirmation": "CREATE objective"}):
            answer = Agent(self.skills).ask("Propose a Java career objective for 2026-12-01.")
        self.assertIn("approval_required", answer)
        self.assertEqual(len(self.runtime.requests), 2)
        self.assertEqual(self.store.list(), [])
        self.assertEqual(self.store.student.goals(), [])

    def test_simple_read_result_and_explicit_final_learning_step_terminate(self):
        self.runtime.responses = [{"tool_calls": [call(
            "learning_lesson", topic="java.inheritance", continue_plan=True)]}]
        with patch.object(self.skills, "execute", return_value={"topic": "java.inheritance"}):
            simple = Agent(self.skills)
            simple.ask("Give me a Java inheritance lesson.")
        self.assertEqual(len(self.runtime.requests), 1)
        self.assertEqual(simple.last_execution["status"], "success")

        self.runtime.responses = [
            {"tool_calls": [call("career_gap", role="java developer", continue_plan=True)]},
            {"tool_calls": [call("learning_next", language="java", topic="java.types", continue_plan=True)]},
        ]
        explicit = Agent(self.skills)
        answer = explicit.ask(
            "Analyze my Java career skill gaps, then recommend the next learning milestone.")
        self.assertIn('"next_topic": "java.types"', answer)
        self.assertEqual(len(self.runtime.requests), 3)
        self.assertEqual(explicit.last_execution["model_calls"], 2)
        self.assertEqual(explicit.last_execution["status"], "success")

    def test_explicit_sequence_continues_without_model_continue_flag(self):
        self.runtime.responses = [
            {"tool_calls": [call("career_gap", role="java developer")]},
            {"tool_calls": [call("learning_next", language="java", topic="java.types")]},
        ]
        agent = Agent(self.skills)
        answer = agent.ask("Analyze my Java career skill gaps, then recommend the next learning milestone.")
        self.assertIn('"next_topic": "java.types"', answer)
        self.assertEqual([step["tool"] for step in agent.last_plan], ["career_gap", "learning_next"])
        self.assertEqual(agent.last_plan[1]["dependencies"], [agent.last_plan[0]["step_id"]])
        self.assertEqual(len(self.runtime.requests), 2)

    def test_completed_action_is_not_executed_twice(self):
        self.runtime.responses = [
            {"tool_calls": [call("list_tasks", continue_plan=True)]},
            {"tool_calls": [call("list_tasks")]},
        ]
        agent = Agent(self.skills)
        original = self.skills.execute
        executed = {"count": 0}

        def counted(name, args, *rest):
            executed["count"] += 1
            return original(name, args, *rest)

        with patch.object(self.skills, "execute", side_effect=counted):
            answer = agent.ask("Show my tasks")
        self.assertEqual(executed["count"], 1)
        self.assertEqual(answer, "No matching tasks.")
        self.assertEqual(len(self.runtime.requests), 1)
        self.assertEqual(agent.last_execution["status"], "success")

    def test_exhausted_action_limit_cannot_report_success(self):
        self.runtime.responses = [
            {"tool_calls": [call("career_gap", role="java developer", continue_plan=True)]},
            {"tool_calls": [call("career_roadmap", role="java developer", continue_plan=True)]},
            {"tool_calls": [call("student_analytics", period="lifetime", continue_plan=True)]},
            {"tool_calls": [call("list_tasks", continue_plan=True)]},
        ]
        agent = Agent(self.skills, max_plan_steps=4)
        answer = agent.ask(
            "Analyze my Java career skill gap, then show a roadmap, then analyze progress, then show tasks, then continue.")
        self.assertIn("Action limit reached", answer)
        self.assertEqual(agent.last_execution["status"], "partial")
        self.assertIn("Action limit reached", agent.last_execution["error"])


if __name__ == "__main__":
    unittest.main()
