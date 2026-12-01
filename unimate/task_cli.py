"""Student-owned task and schedule commands."""
from .runtime import UniMateError
from .student import fields
from .productivity import EDITABLE

ACTIONS = {
    "tasks": ("list", "show", "add", "edit", "move", "complete", "cancel", "delete", "expand", "overdue"),
    "schedule": ("daily", "weekly", "replan", "apply", "conflicts"),
}


def execute(manager, group, action, data):
    if group == "schedule":
        if action == "apply":
            fields(data, {"proposal_id"}, {"proposal_id"})
            return manager.apply(data["proposal_id"])
        if action == "conflicts":
            fields(data, ())
            return {"conflicts":sorted(manager.issues())}
        allowed = {"start", "days", "after"} if action == "replan" else {"start"}
        fields(data, allowed)
        days = data.get("days", 7 if action in {"weekly","replan"} else 1)
        return manager.propose(data.get("start"), days, action == "replan", data.get("after"))
    if action in {"list","overdue"}:
        allowed = {"status","scheduled_date"} if action == "list" else set()
        fields(data, allowed)
        selected = {t["id"] for t in manager.store.list(**data)}
        tasks = [manager.display(t) for t in manager.tasks() if t["id"] in selected]
        return [t for t in tasks if action == "list" or t["overdue"]]
    if action == "expand":
        fields(data, {"through"}, {"through"})
        return manager.expand(data["through"])
    if action == "add":
        return manager.save(None, data)
    keys = {
        "show":set(), "edit":EDITABLE, "move":{"scheduled_date","start","end"},
        "complete":{"actual_minutes"}, "cancel":set(), "delete":{"confirmation"},
    }
    required = {"id"} | ({"scheduled_date"} if action == "move" else set())
    fields(data, keys[action] | {"id"}, required)
    task_id = data.pop("id")
    if task_id is None:
        raise UniMateError("A task id is required.")
    if action == "show":
        return manager.display(manager.row(task_id))
    if action in {"edit","move"}:
        return manager.save(task_id, data)
    if action == "delete":
        return manager.delete(task_id, data.get("confirmation"))
    return manager.status(task_id, "completed" if action == "complete" else "cancelled", data.get("actual_minutes"))
