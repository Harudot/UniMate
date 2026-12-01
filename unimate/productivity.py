"""Task extensions and explicit, durable schedule proposals."""
import hashlib
import json
import re
import uuid
from datetime import date, datetime, timedelta

from . import scheduler
from .runtime import UniMateError
from .student import fields, integer, iso_day, text_value, zone

EDITABLE = {"title", "scheduled_date", "due_date", "priority", "estimated_minutes", "actual_minutes",
            "start", "end", "break_after", "recurrence", "dependencies"}


def time_value(value, end=False):
    if end and value == "24:00":
        return 1440
    if not isinstance(value, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value):
        raise UniMateError("Use 24-hour HH:MM times.")
    return scheduler.minute(value)


class Productivity:
    def __init__(self, store):
        self.store = store
        self.db = store.db

    def tasks(self):
        return [dict(r) for r in self.db.execute("SELECT * FROM tasks ORDER BY id")]

    def dependencies(self):
        result = {}
        for child, parent in self.db.execute("SELECT task_id,prerequisite_id FROM task_dependencies ORDER BY 1,2"):
            result.setdefault(child, []).append(parent)
        return result

    def row(self, task_id):
        integer(task_id, "task ID")
        row = self.db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if not row:
            raise UniMateError(f"Task #{task_id} does not exist.")
        return dict(row)

    def display(self, task):
        result = {key:value for key,value in task.items() if key not in {"request_id","start_minute","end_minute"}}
        for key in ("start", "end"):
            value = task[key + "_minute"]
            result[key] = scheduler.clock(value) if value is not None else None
        result["dependencies"] = self.dependencies().get(task["id"], [])
        result["overdue"] = (task["status"] == "pending" and task["due_date"] is not None
                             and task["due_date"] < self.store.student.today().isoformat())
        return result

    def settings(self, data):
        result = dict(data)
        for key in ("title", "scheduled_date", "due_date"):
            if key in result and (key != "due_date" or result[key] is not None):
                result[key] = text_value(result[key], key, 200) if key == "title" else iso_day(result[key])
        for key, minimum in (("estimated_minutes",1),("actual_minutes",0),("break_after",0)):
            if key in result and (result[key] is not None or key == "break_after"):
                integer(result[key], key, minimum, 1440)
        if "priority" in result and result["priority"] not in ("low","normal","high","urgent"):
            raise UniMateError("Use low, normal, high or urgent priority.")
        if "recurrence" in result and result["recurrence"] not in (None,"daily","weekly"):
            raise UniMateError("Use daily or weekly recurrence, or null to stop it.")
        if {"start","end"} & result.keys():
            fields({k:result[k] for k in ("start","end") if k in result}, {"start","end"}, {"start","end"})
            start, end = result.pop("start"), result.pop("end")
            if (start is None) != (end is None):
                raise UniMateError("Set both start and end, or clear both with null.")
            result["start_minute"] = time_value(start) if start is not None else None
            result["end_minute"] = time_value(end, end=True) if end is not None else None
            if start is not None and result["start_minute"] >= result["end_minute"]:
                raise UniMateError("End must follow start on the same day.")
        return result

    def set_dependencies(self, task_id, parents):
        if not isinstance(parents, list) or len(parents) > 100:
            raise UniMateError("Provide up to 100 prerequisite task IDs.")
        for parent in parents:
            self.row(parent)
        graph = self.dependencies()
        graph[task_id] = parents
        visited, remaining = set(), list(parents)
        while remaining:
            candidate = remaining.pop()
            if candidate == task_id:
                raise UniMateError("Task dependencies cannot form a cycle.")
            if candidate not in visited:
                remaining.extend(graph.get(candidate, []))
                visited.add(candidate)
        self.db.execute("DELETE FROM task_dependencies WHERE task_id=?", (task_id,))
        self.db.executemany("INSERT INTO task_dependencies VALUES(?,?)",
                            [(task_id, parent) for parent in sorted(set(parents))])

    def log(self, task, action):
        data = self.display(task)
        self.store.student.append_event("task_history", task["title"], {"action":action,"task":data},
                                        "task", task_id=task["id"])

    def write(self, task_id, values):
        if values:
            self.db.execute("UPDATE tasks SET " + ",".join(f"{key}=?" for key in values) + " WHERE id=?",
                            (*values.values(), task_id))
        return self.row(task_id)

    def issues(self):
        return scheduler.conflicts(self.tasks(), self.dependencies(), self.store.student.profile())

    def save(self, task_id, data):
        fields(data, EDITABLE, {"title"} if task_id is None else ())
        values = self.settings(data)
        parents = values.pop("dependencies", None)
        if "dependencies" in data and parents is None:
            raise UniMateError("Use [] to clear prerequisites.")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            before = self.issues()
            action = "edited"
            if task_id is None:
                title = values.pop("title")
                day = values.pop("scheduled_date", self.store.student.today().isoformat())
                task_id = self.db.execute("INSERT INTO tasks(title,scheduled_date) VALUES(?,?)", (title,day)).lastrowid
                action = "created"
            else:
                existing = self.row(task_id)
                if "scheduled_date" in values and values["scheduled_date"] != existing["scheduled_date"]:
                    action = "rescheduled"
                    # A date-only edit returns the task to the planning queue.
                    if "start_minute" not in values:
                        values.update(start_minute=None,end_minute=None,break_after=0)
            if values.get("start_minute", 0) is None:
                values["break_after"] = 0
            elif "start_minute" in values:
                values.setdefault("break_after", self.store.student.profile().get("break_minutes", 0))
            task = self.write(task_id, values)
            if task["recurrence"] and not task["occurrence_date"]:
                task = self.write(task_id, {"occurrence_date":task["scheduled_date"]})
            if task["series_id"] and task["recurrence"]:
                raise UniMateError("Set recurrence on the original task.")
            if task["start_minute"] is None and task["break_after"]:
                raise UniMateError("A break requires a scheduled task.")
            if parents is not None:
                self.set_dependencies(task_id, parents)
            issues = self.issues() - before
            if issues:
                raise UniMateError(" ".join(sorted(issues)))
            if action == "created" or task != existing or parents is not None:
                self.log(task, action)
            return self.display(task)

    def status(self, task_id, action, actual=None):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            old = self.row(task_id)
            if action == "completed":
                if old["status"] == "cancelled":
                    raise UniMateError("A cancelled task cannot be completed.")
                for parent in self.dependencies().get(task_id, []):
                    if self.row(parent)["status"] != "completed":
                        raise UniMateError(f"Complete prerequisite #{parent} first.")
            values = {"status":action}
            if actual is not None:
                values["actual_minutes"] = integer(actual, "actual_minutes", 0, 1440)
            if action == "cancelled":
                values.update(start_minute=None,end_minute=None,break_after=0)
            task = self.write(task_id, values)
            if task != old:
                self.log(task, action)
            return self.display(task)

    def delete(self, task_id, confirmation):
        if confirmation != f"DELETE {integer(task_id, 'task ID')}":
            raise UniMateError(f"To delete, supply confirmation 'DELETE {task_id}'.")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            task = self.row(task_id)
            if self.db.execute("SELECT 1 FROM task_dependencies WHERE prerequisite_id=?", (task_id,)).fetchone():
                raise UniMateError("Remove this task from dependant tasks before deleting it.")
            self.log(task, "deleted")
            if task["series_id"] is not None:
                self.db.execute("INSERT OR IGNORE INTO deleted_occurrences VALUES(?,?)",
                                (task["series_id"], task["occurrence_date"]))
            self.db.execute("DELETE FROM tasks WHERE id=?", (task_id,))
        return {"deleted_task_id":task_id}

    def expand(self, through):
        end = date.fromisoformat(iso_day(through))
        today = self.store.student.today()
        if not today <= end <= today + timedelta(days=90):
            raise UniMateError("Expand through a date within the next 90 days.")
        created = []
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            deleted = {(r[0],r[1]) for r in self.db.execute("SELECT * FROM deleted_occurrences")}
            for original in self.tasks():
                if not original["recurrence"] or original["status"] == "cancelled":
                    continue
                anchor = date.fromisoformat(original["occurrence_date"] or original["scheduled_date"])
                if anchor >= end:
                    continue
                step = 1 if original["recurrence"] == "daily" else 7
                count = max(1, ((today-anchor).days + step - 1) // step)
                current = anchor + timedelta(days=count*step)
                offset = (date.fromisoformat(original["due_date"])-anchor).days if original["due_date"] else None
                while current <= end:
                    occurrence = current.isoformat()
                    if (original["id"], occurrence) in deleted:
                        current += timedelta(days=step)
                        continue
                    due = (current + timedelta(days=offset)).isoformat() if offset is not None else None
                    cursor = self.db.execute("""INSERT INTO tasks(title,scheduled_date,due_date,priority,estimated_minutes,series_id,occurrence_date)
                        VALUES(?,?,?,?,?,?,?) ON CONFLICT(series_id,occurrence_date) DO NOTHING""",
                        (original["title"],occurrence,due,original["priority"],original["estimated_minutes"],
                         original["id"],occurrence))
                    if cursor.rowcount:
                        child = self.row(cursor.lastrowid)
                        self.set_dependencies(child["id"], self.dependencies().get(original["id"], []))
                        self.log(child, "recurrence_created")
                        created.append(child["id"])
                    current += timedelta(days=step)
        return {"created_task_ids":created}

    def fingerprint(self):
        data = (self.tasks(), self.dependencies(), self.store.student.profile())
        return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()

    def cutoff(self):
        name = self.store.student.profile().get("timezone")
        now = datetime.now(zone(name)) if name else datetime.now()
        return now.date().isoformat(), now.hour*60 + now.minute + bool(now.second or now.microsecond)

    def propose(self, start=None, days=1, replan=False, after=None):
        integer(days, "days", 1, 7)
        if type(replan) is not bool:
            raise UniMateError("replan must be true or false.")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            now = self.cutoff()
            cutoff = now
            start = iso_day(start) if start is not None else cutoff[0]
            if start < cutoff[0] or date.fromisoformat(start) > date.max-timedelta(days=days-1):
                raise UniMateError("Choose a current or future planning date.")
            if after is not None:
                cutoff = max(cutoff, (start, time_value(after)))
            proposal = scheduler.plan(self.tasks(), self.dependencies(), self.store.student.profile(),
                                      start, days, now, cutoff, replan)
            proposal_id = uuid.uuid4().hex
            self.db.execute("INSERT INTO schedule_proposals(id,fingerprint,payload) VALUES(?,?,?)",
                            (proposal_id,self.fingerprint(),json.dumps(proposal)))
        return {"proposal_id":proposal_id, **proposal, "approval_required":True,
                "confirmation":f"APPLY SCHEDULE {proposal_id}"}

    def apply_confirmed(self, proposal_id, confirmation):
        expected = f"APPLY SCHEDULE {text_value(proposal_id, 'proposal_id', 32)}"
        if confirmation != expected:
            raise UniMateError(f"To apply this schedule, supply confirmation '{expected}'.")
        return self.apply(proposal_id)

    def apply(self, proposal_id):
        proposal_id = text_value(proposal_id, "proposal_id", 32)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT * FROM schedule_proposals WHERE id=?", (proposal_id,)).fetchone()
            if not row:
                raise UniMateError("Schedule proposal not found.")
            proposal = json.loads(row["payload"])
            if row["applied"]:
                return {"applied":True,"proposal_id":proposal_id,"already_applied":True}
            if row["fingerprint"] != self.fingerprint():
                raise UniMateError("Tasks or availability changed. Generate a fresh proposal.")
            if proposal["conflicts"]:
                raise UniMateError("Resolve the reported conflicts before applying.")
            cutoff = self.cutoff()
            for block in proposal["blocks"]:
                if (block["scheduled_date"],block["start_minute"]) < cutoff:
                    raise UniMateError("A proposed slot has already started. Generate a fresh proposal.")
            for task_id in proposal["unschedule"]:
                task = self.write(task_id, {"start_minute":None,"end_minute":None,"break_after":0})
                self.log(task, "unscheduled")
            for block in proposal["blocks"]:
                values = {k:block[k] for k in ("scheduled_date","start_minute","end_minute","break_after")}
                self.log(self.write(block["id"], values), "scheduled")
            self.db.execute("UPDATE schedule_proposals SET applied=1 WHERE id=?", (proposal_id,))
        return {"applied":True,"proposal_id":proposal_id,"scheduled_count":len(proposal["blocks"])}
