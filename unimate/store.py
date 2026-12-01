"""Transactional local task storage and shared knowledge-index connection."""
import sqlite3
from pathlib import Path

from .migrations import migrate
from .productivity import Productivity
from .runtime import UniMateError
from .student import Student, iso_day as day


class Store:
    def __init__(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(directory / "unimate.sqlite3", timeout=15)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        try:
            migrate(self.db)
        except Exception:
            self.db.close()
            raise
        self.student = Student(self.db)
        self.productivity = Productivity(self)

    def add(self, title, scheduled_date=None, due_date=None, request_id=None, *, origin="student"):
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200:
            raise UniMateError("Enter a task title of 1 to 200 characters.")
        scheduled = self.student.today().isoformat() if scheduled_date is None else day(scheduled_date)
        due = None if due_date is None else day(due_date)
        with self.db:
            return self.insert_task(title.strip(), scheduled, due, request_id, origin=origin)

    def insert_task(self, title, scheduled, due, request_id, *, origin, estimated_minutes=None, goal_id=None):
        """Insert already validated fields and history inside the caller's transaction."""
        cursor = self.db.execute("""
            INSERT INTO tasks(title, scheduled_date, due_date, request_id, estimated_minutes)
            VALUES (?, ?, ?, ?, ?) ON CONFLICT(request_id) DO NOTHING
        """, (title, scheduled, due, request_id, estimated_minutes))
        row = (self.db.execute("SELECT * FROM tasks WHERE id=?", (cursor.lastrowid,)).fetchone()
               if cursor.rowcount else self.db.execute("SELECT * FROM tasks WHERE request_id=?", (request_id,)).fetchone())
        if cursor.rowcount:
            if goal_id is not None:
                self.student.goal(goal_id)
                self.db.execute("INSERT INTO goal_tasks VALUES(?,?)", (goal_id, row["id"]))
            self.student.append_event("task_history", row["title"],
                {"action":"created", "origin":origin, "scheduled_date":scheduled, "due_date":due}, "task",
                goal_id=goal_id, task_id=row["id"])
        return self.public(row)

    @staticmethod
    def public(row):
        return {key: row[key] for key in ("id", "title", "scheduled_date", "due_date", "status")}

    def list(self, scheduled_date=None, status=None):
        conditions, values = [], []
        if scheduled_date is not None:
            conditions.append("scheduled_date=?")
            values.append(day(scheduled_date))
        if status is not None:
            if status not in ("pending", "completed", "cancelled"):
                raise UniMateError("Choose pending, completed or cancelled.")
            conditions.append("status=?")
            values.append(status)
        sql = "SELECT * FROM tasks"
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        rows = self.db.execute(sql + " ORDER BY scheduled_date,id", values)
        return [self.public(row) for row in rows]

    def change(self, task_id, scheduled_date=None):
        if scheduled_date is None:
            result = self.productivity.status(task_id, "completed")
        else:
            result = self.productivity.save(task_id, {"scheduled_date": scheduled_date})
        return self.public(result)
