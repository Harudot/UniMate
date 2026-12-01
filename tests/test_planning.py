import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from unimate.agent import Agent
from unimate.knowledge import Knowledge
from unimate.planning import PlannedAction, StructuredPlan, configured_plan_limit
from unimate.runtime import UniMateError
from unimate.skills import Skills, validate
from unimate.store import Store
from unimate.write_intent import requested_steps


def call(name, **arguments):
    return {"function": {"name": name, "arguments": arguments}}


class FakeRuntime:
    settings = SimpleNamespace(embedding="test-vectors")

    def __init__(self):
        self.responses = []
        self.requests = []

    def chat(self, messages, tools=None):
        self.requests.append((list(messages), tools))
        return self.responses.pop(0)

    def embed(self, texts):
        return [[1.0, 0.0] for _ in texts]


class StructuredPlanningTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Store(Path(temp.name))
        self.addCleanup(self.store.db.close)
        self.runtime = FakeRuntime()
        self.skills = Skills(self.store, Knowledge(self.store, self.runtime), self.runtime)

    def test_single_step_has_contract_status_and_outcome(self):
        plan = StructuredPlan(validate)
        action = PlannedAction("read_tasks", "list_tasks", {}, expected_outcome="Stored tasks are returned.")
        self.assertEqual(plan.add([action]), [action])
        plan.start("read_tasks")
        plan.attempt("read_tasks")
        plan.complete("read_tasks")
        self.assertEqual(plan.snapshot(), [{
            "step_id": "read_tasks", "tool": "list_tasks", "arguments": {}, "dependencies": [],
            "status": "completed", "expected_outcome": "Stored tasks are returned.",
            "attempts": 1, "observation": {"outcome": "success", "result": None},
        }])

    def test_multi_step_dependencies_are_deterministically_ordered(self):
        plan = StructuredPlan(validate)
        second = PlannedAction("summary", "student_summary", {}, ("tasks",))
        first = PlannedAction("tasks", "list_tasks", {})
        self.assertEqual([step.step_id for step in plan.add([second, first])], ["tasks", "summary"])
        plan.start("tasks")
        plan.attempt("tasks")
        with self.assertRaisesRegex(UniMateError, "dependencies"):
            plan.start("summary")
        plan.complete("tasks")
        plan.start("summary")
        plan.attempt("summary")
        plan.complete("summary")

    def test_invalid_and_circular_dependencies_are_rejected(self):
        with self.assertRaisesRegex(UniMateError, "invalid dependency"):
            StructuredPlan(validate).add([PlannedAction("a", "list_tasks", {}, ("missing",))])
        with self.assertRaisesRegex(UniMateError, "circular"):
            StructuredPlan(validate).add([
                PlannedAction("a", "list_tasks", {}, ("b",)),
                PlannedAction("b", "student_summary", {}, ("a",)),
            ])

    def test_unknown_tool_and_invalid_arguments_are_rejected_before_execution(self):
        for action in (PlannedAction("a", "run_shell", {}),
                       PlannedAction("b", "move_task", {"task_id": 1})):
            with self.subTest(tool=action.tool):
                with self.assertRaises(UniMateError):
                    StructuredPlan(validate).add([action])
        self.assertEqual(self.store.list(), [])

    def test_configurable_maximum_is_bounded_and_enforced(self):
        with self.assertRaisesRegex(UniMateError, "between"):
            configured_plan_limit(13)
        plan = StructuredPlan(validate, 1)
        plan.add([PlannedAction("a", "list_tasks", {})])
        with self.assertRaisesRegex(UniMateError, "limit"):
            plan.add([PlannedAction("b", "student_summary", {})])

    def test_agent_validates_whole_plan_then_executes_dependency_order(self):
        self.runtime.responses = [{"tool_calls": [
            call("student_summary", step_id="summary", depends_on=["tasks"],
                 expected_outcome="Student summary is returned."),
            call("list_tasks", step_id="tasks", expected_outcome="Tasks are returned."),
        ]}]
        agent = Agent(self.skills)
        answer = agent.ask("Show my tasks and then show my recorded student summary.")
        self.assertTrue(answer.startswith("No matching tasks."))
        self.assertEqual([item["status"] for item in agent.last_plan], ["completed", "completed"])
        sent = self.runtime.requests[0][1][0]["function"]["parameters"]["properties"]
        self.assertIn("depends_on", sent)
        self.assertIn("expected_outcome", sent)
        self.assertEqual(sent["step_id"]["pattern"], "^[A-Za-z][A-Za-z0-9_-]{0,31}$")
        self.assertEqual(sent["depends_on"]["items"]["pattern"], sent["step_id"]["pattern"])

    def test_agent_rejects_invalid_batch_before_any_action(self):
        self.runtime.responses = [{"tool_calls": [call("list_tasks"), call("run_shell")]}]
        agent = Agent(self.skills)
        with self.assertRaisesRegex(UniMateError, "Unknown tool"):
            agent.ask("Show my tasks and then run the next action.")
        self.assertEqual(agent.last_plan, [])
        self.assertEqual(self.store.list(), [])

    def test_terminal_career_result_and_genuine_follow_up_are_distinguished(self):
        self.runtime.responses = [{"tool_calls": [call("career_gap", role="java developer", continue_plan=True)]}]
        agent = Agent(self.skills)
        self.assertIn('"role": "Java Developer"', agent.ask("Analyze my Java developer skill gaps."))
        self.assertEqual(len(self.runtime.requests), 1)

        self.runtime.responses = [
            {"tool_calls": [call("career_gap", role="java developer", continue_plan=True)]},
            {"tool_calls": [call("list_tasks")]},
        ]
        answer = Agent(self.skills).ask("Analyze my Java developer skill gaps and then show my tasks.")
        self.assertIn("No matching tasks.", answer)
        self.assertEqual(len(self.runtime.requests), 3)

        self.runtime.responses = [
            {"tool_calls": [call("career_gap", role="java developer", continue_plan=True)]},
            {"tool_calls": [call("career_roadmap", role="java developer")]},
        ]
        answer = Agent(self.skills).ask("Show my skill gap analysis and career roadmap.")
        self.assertIn('"stages"', answer)
        self.assertEqual(len(self.runtime.requests), 5)

    def test_existing_intent_and_csv_routing_remain_specific(self):
        self.assertEqual(requested_steps("Analyze my Java developer skill gaps."), ([], []))
        self.assertEqual(requested_steps("Analyze the attached CSV dataset."), ([], ["analyze_csv"]))
        self.assertEqual(requested_steps("Show my tasks"), ([], ["list_tasks"]))


if __name__ == "__main__":
    unittest.main()
