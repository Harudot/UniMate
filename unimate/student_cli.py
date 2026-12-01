"""Explicit student-owned commands shared by the terminal and interactive chat."""
import json
from .runtime import UniMateError
from .student import fields, integer
from . import learning_cli, task_cli

ACTIONS = {
    "profile": ("show", "set", "delete"),
    "memory": ("list", "add"),
    "goals": ("list", "show", "add", "edit", "complete", "link", "unlink", "delete"),
    "learn": tuple(learning_cli.COMMANDS),
    **task_cli.ACTIONS,
}


def register(sub):
    for group, actions in ACTIONS.items():
        parser = sub.add_parser(group, help=f"manage persistent student {group}")
        parser.add_argument("action", choices=actions)
        parser.add_argument("--json", metavar="OBJECT", help="JSON arguments; otherwise read piped stdin")


def execute(student, group, action, raw, productivity=None, learning=None):
    if action not in ACTIONS[group]:
        raise UniMateError("Choose an action: " + ", ".join(ACTIONS[group]))
    if len(raw) > 20000:
        raise UniMateError("Student command arguments exceed 20000 characters.")
    try:
        data = json.loads(raw or "{}")
    except ValueError as exc:
        raise UniMateError("Enter a valid JSON object.") from exc
    if not isinstance(data, dict):
        raise UniMateError("Enter a JSON object.")
    if group == "learn":
        return learning_cli.execute(learning, action, data)
    if group in task_cli.ACTIONS:
        return task_cli.execute(productivity, group, action, data)
    if group == "profile":
        if action == "set":
            return student.update_profile(data)
        fields(data, ())
        return student.profile() if action == "show" else student.delete_profile()
    if group == "memory":
        if action == "add":
            return student.record(data)
        fields(data, {"kind","limit"})
        return student.history(**data)
    if action == "list":
        fields(data, {"category","cadence","status","target_date"})
        return student.goals(**data)
    if action == "add":
        return student.save_goal(data)
    if "id" not in data:
        raise UniMateError("A goal id is required.")
    goal_id = integer(data.pop("id"), "goal id")
    if action == "edit":
        return student.save_goal(data, goal_id)
    if action == "complete":
        fields(data, {"evidence"}, {"evidence"})
        return student.complete_goal(goal_id, data["evidence"])
    if action in ("link", "unlink"):
        fields(data, {"task_id"}, {"task_id"})
        return student.link(goal_id, data["task_id"], remove=action=="unlink")
    fields(data, ())
    if action == "delete":
        return student.delete_goal(goal_id)
    return student.goal(goal_id)
