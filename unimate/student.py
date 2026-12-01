"""Shared personal data for the single student who owns this data directory."""
import json
import re
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .runtime import UniMateError

WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
PROFILE_FIELDS = {
    "programming_experience", "preferred_language", "learning_preferences", "career_goals",
    "available_study_hours", "weekly_availability", "fixed_commitments",
    "session_minutes", "break_minutes", "timezone", "daily_workload_minutes",
}
MEMORY_KINDS = {"learning_history", "completed_topic", "assessment", "weakness", "study_session", "career_milestone"}


def fields(data, allowed, required=()):
    if not isinstance(data, dict) or set(data) - set(allowed) or set(required) - set(data):
        raise UniMateError("Invalid or missing fields. Allowed: " + ", ".join(sorted(allowed)))


def text_value(value, label, limit=500):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= limit:
        raise UniMateError(f"{label} must contain 1 to {limit} characters.")
    return value.strip()


def integer(value, label, minimum=1, maximum=2**63-1):
    if type(value) is not int or not minimum <= value <= maximum:
        raise UniMateError(f"{label} must be an integer from {minimum} to {maximum}.")
    return value


def iso_day(value):
    try:
        if isinstance(value, str) and date.fromisoformat(value).isoformat() == value:
            return value
    except ValueError:
        pass
    raise UniMateError("Use a date in YYYY-MM-DD format.")


def slots(value, commitments):
    if not isinstance(value, list) or len(value) > 64:
        raise UniMateError("Provide a list of at most 64 time blocks.")
    result = []
    for block in value:
        required = {"start", "end", "title"} if commitments else {"start", "end", "weekday"}
        allowed = required | ({"weekday", "date"} if commitments else set())
        fields(block, allowed, required)
        if ("weekday" in block) == ("date" in block):
            raise UniMateError("Specify exactly one weekday or date per time block.")
        item = dict(block)
        if "date" in item:
            iso_day(item["date"])
        else:
            item["weekday"] = text_value(item["weekday"], "weekday").lower()
            if item["weekday"] not in WEEKDAYS:
                raise UniMateError("Use an English weekday name.")
        if commitments:
            item["title"] = text_value(item["title"], "title", 200)
        for key in ("start", "end"):
            if not isinstance(item[key], str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", item[key]):
                raise UniMateError("Use 24-hour HH:MM times.")
        if item["start"] >= item["end"]:
            raise UniMateError("The end must be later than the start on the same day.")
        result.append(item)
    return result


def zone(value):
    value = text_value(value, "timezone", 100)
    if value == "UTC":
        return timezone.utc
    try:
        return ZoneInfo(value)
    except (ValueError, ZoneInfoNotFoundError) as exc:
        raise UniMateError("Use an installed IANA timezone (e.g. Asia/Ulaanbaatar). On Windows install tzdata if needed.") from exc


def profile_value(key, value):
    if key == "programming_experience":
        return text_value(value, key)
    if key == "preferred_language":
        language = text_value(value, key).lower()
        if language not in ("python", "java"):
            raise UniMateError("Choose Python or Java.")
        return language
    if key in ("learning_preferences", "career_goals"):
        if not isinstance(value, list) or len(value) > 20:
            raise UniMateError(f"{key} must be a list of up to 20 entries.")
        return [text_value(item, key, 200) for item in value]
    if key == "available_study_hours":
        if type(value) not in (int, float) or not 0 <= value <= 168:
            raise UniMateError("available_study_hours must be 0 to 168 hours per week.")
        return value
    if key in ("weekly_availability", "fixed_commitments"):
        return slots(value, key == "fixed_commitments")
    if key == "timezone":
        value = text_value(value, key)
        zone(value)
        return value
    return integer(value, key, 1 if key == "session_minutes" else 0, 1440)


class Student:
    def __init__(self, db):
        self.db = db

    def profile(self):
        row = self.db.execute("SELECT settings FROM student_profile WHERE id=1").fetchone()
        return json.loads(row[0]) if row else {}

    def update_profile(self, changes):
        fields(changes, PROFILE_FIELDS)
        if not changes:
            raise UniMateError("Provide at least one profile field.")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            profile = self.profile()
            for key, value in changes.items():
                if value is None:
                    profile.pop(key, None)
                else:
                    profile[key] = profile_value(key, value)
            self.db.execute("""INSERT INTO student_profile VALUES(1,?)
                ON CONFLICT(id) DO UPDATE SET settings=excluded.settings""", (json.dumps(profile),))
        return profile

    def delete_profile(self):
        with self.db:
            removed = self.db.execute("DELETE FROM student_profile WHERE id=1").rowcount
        return {"profile_deleted": bool(removed)}

    def today(self):
        name = self.profile().get("timezone")
        return datetime.now(zone(name)).date() if name else date.today()

    def append_event(self, kind, topic, details, source, goal_id=None, task_id=None):
        """Append inside the caller's transaction."""
        return self.db.execute("""INSERT INTO student_events(kind,topic,details,source,goal_id,task_id)
            VALUES(?,?,?,?,?,?)""", (kind, text_value(topic, "topic"), json.dumps(details), source, goal_id, task_id)).lastrowid

    def record(self, data):
        kind = data.get("kind") if isinstance(data, dict) else None
        if not isinstance(kind, str) or kind not in MEMORY_KINDS:
            raise UniMateError("Choose a student memory kind: " + ", ".join(sorted(MEMORY_KINDS)))
        extra = {"earned", "possible"} if kind == "assessment" else {"minutes"} if kind == "study_session" else set()
        fields(data, {"kind","topic","note","date","goal_id"} | extra, {"kind","topic"} | extra)
        details = {"date": iso_day(data["date"]) if "date" in data else self.today().isoformat()}
        if "note" in data:
            details["note"] = text_value(data["note"], "note", 1000)
        if kind == "assessment":
            possible = integer(data["possible"], "possible", 1, 1_000_000)
            earned = integer(data["earned"], "earned", 0, possible)
            details.update(earned=earned, possible=possible, percent=round(100 * earned / possible, 2))
        elif kind == "study_session":
            details["minutes"] = integer(data["minutes"], "minutes", 1, 1440)
        goal_id = integer(data["goal_id"], "goal_id") if "goal_id" in data else None
        with self.db:
            if goal_id is not None:
                self.goal(goal_id)
            event_id = self.append_event(kind, data["topic"], details, "student", goal_id)
        return {"id":event_id, "kind":kind, "details":details}

    def history(self, kind=None, limit=30):
        integer(limit, "limit", 1, 1000)
        sql = "SELECT * FROM student_events"
        args = []
        if kind is not None:
            if not isinstance(kind, str) or kind not in MEMORY_KINDS | {"task_history","goal_completed"}:
                raise UniMateError("Unknown memory kind.")
            sql += " WHERE kind=?"
            args.append(kind)
        rows = self.db.execute(sql + " ORDER BY id DESC LIMIT ?", (*args, limit))
        return [{**dict(row), "details":json.loads(row["details"])} for row in rows]

    def goal(self, goal_id):
        integer(goal_id, "goal_id")
        row = self.db.execute("SELECT * FROM goals WHERE id=?", (goal_id,)).fetchone()
        if row is None:
            raise UniMateError(f"Goal {goal_id} does not exist.")
        tasks = self.db.execute("SELECT task_id FROM goal_tasks WHERE goal_id=? ORDER BY task_id", (goal_id,))
        return {**dict(row), "task_ids":[r[0] for r in tasks]}

    def goals(self, category=None, cadence=None, status=None, target_date=None):
        where, values = [], []
        for key, value, options in (("category", category, ("academic","learning","career")),
                                    ("cadence", cadence, ("once","daily","weekly"))):
            if value is not None:
                if value not in options:
                    raise UniMateError(f"Invalid goal {key}.")
                where.append(key + "=?")
                values.append(value)
        if status is not None:
            if status not in ("open","completed"):
                raise UniMateError("Choose open or completed.")
            where.append("completed_at IS NULL" if status == "open" else "completed_at IS NOT NULL")
        if target_date is not None:
            where.append("target_date=?")
            values.append(iso_day(target_date))
        sql = "SELECT id FROM goals"
        if where:
            sql += " WHERE " + " AND ".join(where)
        return [self.goal(r[0]) for r in self.db.execute(sql + " ORDER BY target_date,id", values)]

    def delete_goal(self, goal_id):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.goal(goal_id)
            if self.db.execute("SELECT 1 FROM goals WHERE parent_id=?", (goal_id,)).fetchone():
                raise UniMateError("Remove the child milestones before deleting their goal.")
            self.db.execute("DELETE FROM goals WHERE id=?", (goal_id,))
        return {"deleted_goal_id": goal_id}

    def save_goal(self, data, goal_id=None):
        keys = {"title","category","cadence","target_date","criteria"}
        fields(data, keys | ({"parent_id"} if goal_id is None else set()),
               {"title","category","target_date","criteria"} if goal_id is None else ())
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            current = self.goal(goal_id) if goal_id is not None else {"cadence":"once"}
            if current.get("completed_at"):
                raise UniMateError("Completed goals retain their original criteria.")
            values = {**current, **data}
            if values["category"] not in ("academic","learning","career") or values["cadence"] not in ("once","daily","weekly"):
                raise UniMateError("Use an academic, learning or career goal and once, daily or weekly cadence.")
            params = (text_value(values["title"], "title", 200), values["category"], values["cadence"],
                      iso_day(values["target_date"]), text_value(values["criteria"], "criteria"))
            if goal_id is None:
                parent = data.get("parent_id")
                if parent is not None and self.goal(parent)["completed_at"]:
                    raise UniMateError("Choose an active parent goal.")
                goal_id = self.db.execute("""INSERT INTO goals(title,category,cadence,target_date,criteria,parent_id)
                    VALUES(?,?,?,?,?,?)""", (*params, parent)).lastrowid
            else:
                self.db.execute("UPDATE goals SET title=?,category=?,cadence=?,target_date=?,criteria=? WHERE id=?", (*params, goal_id))
            return self.goal(goal_id)

    def link(self, goal_id, task_id, remove=False):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.goal(goal_id)
            if not self.db.execute("SELECT 1 FROM tasks WHERE id=?", (integer(task_id, "task_id"),)).fetchone():
                raise UniMateError("Task does not exist.")
            if remove:
                self.db.execute("DELETE FROM goal_tasks WHERE goal_id=? AND task_id=?", (goal_id, task_id))
            else:
                self.db.execute("INSERT OR IGNORE INTO goal_tasks VALUES(?,?)", (goal_id, task_id))
            return self.goal(goal_id)

    def complete_goal(self, goal_id, evidence):
        evidence = text_value(evidence, "evidence", 1000)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            g = self.goal(goal_id)
            if not g["completed_at"]:
                if self.db.execute("SELECT 1 FROM goals WHERE parent_id=? AND completed_at IS NULL", (goal_id,)).fetchone():
                    raise UniMateError("Finish the open milestones first.")
                self.db.execute("UPDATE goals SET completed_at=CURRENT_TIMESTAMP,evidence=? WHERE id=?", (evidence,goal_id))
                kind = "career_milestone" if g["category"] == "career" else "goal_completed"
                self.append_event(kind,g["title"],{"evidence":evidence},"goal",goal_id)
            return self.goal(goal_id)

    def context(self):
        """A bounded view of recorded facts; settings and notes are untrusted data."""
        profile = self.profile()
        prefs = {k: profile[k] for k in ("programming_experience","preferred_language","learning_preferences",
                 "career_goals","available_study_hours","session_minutes","break_minutes","timezone") if k in profile}
        for k, value in prefs.items():
            if isinstance(value, list):
                prefs[k] = [s[:100] for s in value[:3]]
            elif isinstance(value, str):
                prefs[k] = value[:200]
        for k in ("weekly_availability", "fixed_commitments"):
            if profile.get(k):
                prefs[k] = profile[k][:3]
        goals = [dict(r) for r in self.db.execute("""SELECT title,category,target_date FROM goals
                 WHERE completed_at IS NULL ORDER BY target_date,id LIMIT 3""")]
        records = {}
        for kind in ("assessment","weakness","completed_topic","study_session","career_milestone","learning_history","task_history"):
            latest = self.history(kind, 1)
            if latest:
                event = latest[0]
                records[kind] = {"topic":event["topic"][:100], "source":event["source"],
                                 **{k:v for k,v in event["details"].items() if k in {"date","minutes","percent","action","tool","origin"}}}
        return {k:v for k,v in {"profile":prefs, "active_goals":goals, "recorded":records}.items() if v}
