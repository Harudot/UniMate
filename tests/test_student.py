"""Phase 2 regressions. All writes target disposable databases."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from unittest.mock import patch

from unimate.agent import Agent
from unimate.attachments import Attachment
from unimate.knowledge import Knowledge
from unimate.runtime import UniMateError
from unimate.skills import Skills
from unimate.store import Store
from unimate import migrations, student_cli
from tests.test_app import FakeRuntime, call, ROOT


PROFILE = {
    "programming_experience":"Second year, knows loops", "preferred_language":"Java",
    "learning_preferences":["worked examples"], "career_goals":["Backend engineer"],
    "available_study_hours":7.5, "session_minutes":45, "break_minutes":10,
    "timezone":"UTC",
    "weekly_availability":[{"weekday":"Monday","start":"18:00","end":"20:00"}],
    "fixed_commitments":[{"title":"Networks","date":"2026-12-01","start":"09:00","end":"11:00"}],
}
GOAL = {"title":"Build a Java project", "category":"career", "cadence":"weekly",
        "target_date":"2026-12-07","criteria":"Demonstrate the CLI."}


class MigrationTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.path = Path(t.name)
        self.file = self.path / "unimate.sqlite3"
        with sqlite3.connect(self.file) as db:
            # Frozen V1 fixture, independent of the migrator.
            db.executescript("""
                CREATE TABLE tasks(id INTEGER PRIMARY KEY,title TEXT NOT NULL,scheduled_date TEXT NOT NULL,
                    due_date TEXT,status TEXT NOT NULL DEFAULT 'pending',request_id TEXT UNIQUE);
                CREATE INDEX tasks_by_date ON tasks(scheduled_date);
                CREATE TABLE documents(source TEXT PRIMARY KEY,language TEXT NOT NULL,digest TEXT NOT NULL,model TEXT NOT NULL);
                CREATE TABLE chunks(source TEXT NOT NULL REFERENCES documents(source) ON DELETE CASCADE,ordinal INTEGER NOT NULL,
                    body TEXT NOT NULL,vector BLOB NOT NULL,PRIMARY KEY(source,ordinal));
                INSERT INTO tasks VALUES(42,'Due work','2026-11-28','2026-12-01','completed','old-key');
                INSERT INTO documents VALUES('java/note','java','digest','embedding');
                INSERT INTO chunks VALUES('java/note',1,'Notes',X'0000803F');
            """)
        db.close()

    def snapshot(self):
        db = sqlite3.connect(self.file)
        try:
            return [db.execute(query).fetchall() for query in (
                "SELECT id,title,scheduled_date,due_date,status,request_id FROM tasks",
                "SELECT * FROM documents", "SELECT * FROM chunks",
            )]
        finally:
            db.close()

    def test_migration_keeps_records_and_reopens(self):
        old = self.snapshot()
        for _ in range(2):
            store = Store(self.path)
            try:
                self.assertEqual(store.db.execute("pragma user_version").fetchone()[0], migrations.VERSION)
                self.assertEqual(store.db.execute("pragma foreign_key_check").fetchall(), [])
                self.assertEqual(store.student.history(), [])
            finally:
                store.db.close()
        self.assertEqual(self.snapshot(), old)

    def test_failed_ddl_rolls_back_and_retry_succeeds(self):
        old = self.snapshot()
        with patch.object(migrations,"UPGRADE",migrations.UPGRADE + ("INVALID SQL",)):
            with self.assertRaises(sqlite3.OperationalError):
                Store(self.path)
        db = sqlite3.connect(self.file)
        self.assertEqual(db.execute("pragma user_version").fetchone()[0], 0)
        self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='student_profile'").fetchone())
        db.close()
        self.assertEqual(self.snapshot(), old)
        Store(self.path).db.close()

    def test_newer_schema_rejected(self):
        db = sqlite3.connect(self.file)
        db.execute("PRAGMA user_version=9")
        db.close()
        with self.assertRaisesRegex(UniMateError, "version 9"):
            Store(self.path)

    def test_database_constraints_protect_new_writes(self):
        store = Store(self.path)
        try:
            for status, day in [("unknown","2026-11-27"),("pending","2026-02-30")]:
                with self.assertRaises(sqlite3.IntegrityError), store.db:
                    store.db.execute("UPDATE tasks SET status=?,scheduled_date=? WHERE id=42", (status,day))
            self.assertEqual(store.list()[0]["status"], "completed")
        finally:
            store.db.close()

    def test_concurrent_migration_and_profile_patch(self):
        def run(pair):
            store = Store(self.path)
            try:
                store.student.update_profile(dict([pair]))
            finally:
                store.db.close()
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(run, [("session_minutes",30),("break_minutes",10)]))
        store = Store(self.path)
        try:
            self.assertEqual(store.student.profile(), {"session_minutes":30, "break_minutes":10})
        finally:
            store.db.close()


class StudentTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.path = Path(t.name)
        self.store = Store(self.path)
        self.addCleanup(self.store.db.close)
        self.student = self.store.student
        self.r = FakeRuntime()
        self.agent = Agent(Skills(self.store,Knowledge(self.store,self.r),self.r))

    def test_profile_validation_and_delete(self):
        saved = self.student.update_profile(PROFILE)
        self.assertEqual(saved["preferred_language"], "java")
        for change in [{"break_minutes":-1}, {"session_minutes":False},{"available_study_hours":169},
                       {"timezone":"Unknown/City"}, {"fixed_commitments":[{}]},
                       {"weekly_availability":[{"weekday":"monday","start":"15:00","end":"09:00"}]}]:
            with self.assertRaises(UniMateError):
                self.student.update_profile({"programming_experience":"overwritten", **change})
            self.assertEqual(self.student.profile(), saved)
        self.student.update_profile({"break_minutes":None})
        self.assertNotIn("break_minutes", self.student.profile())
        self.student.record({"kind":"weakness","topic":"Arrays"})
        self.student.delete_profile()
        self.assertEqual(self.student.profile(), {})
        self.assertEqual(self.student.history()[0]["kind"], "weakness")

    def test_local_day_drives_task_and_session_date(self):
        self.student.update_profile({"timezone":"Asia/Ulaanbaatar"})
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2026,12,1,18,tzinfo=timezone.utc).astimezone(tz)
        with patch("unimate.student.datetime",Clock):
            self.assertEqual(self.store.add("Study")["scheduled_date"], "2026-12-02")
            event = self.student.record({"kind":"study_session","topic":"Lists","minutes":25})
            self.assertEqual(event["details"]["date"],"2026-12-02")

    def test_goals_milestones_and_task_links(self):
        parent = self.student.save_goal(GOAL)["id"]
        child = self.student.save_goal({**GOAL,"title":"Design CLI","cadence":"daily","parent_id":parent})["id"]
        self.student.save_goal({"target_date":"2026-12-06"}, child)
        self.assertEqual([g["id"] for g in self.student.goals(cadence="daily")],[child])
        task = self.store.add("Write parser")["id"]
        self.student.link(child,task)
        self.assertEqual(self.student.link(child,task)["task_ids"],[task])
        self.assertEqual(self.student.link(child,task,remove=True)["task_ids"],[])
        self.student.link(child,task)
        with self.assertRaises(UniMateError):
            self.student.complete_goal(parent,"Too soon")
        with self.assertRaises(UniMateError):
            self.student.delete_goal(parent)
        with self.assertRaises(UniMateError):
            self.student.link(child,999)
        self.student.complete_goal(child,"Passed parser tests")
        self.student.complete_goal(child,"Passed parser tests")
        self.student.complete_goal(parent,"Demo delivered")
        self.assertEqual(len(self.student.history("career_milestone")),2)
        self.student.delete_goal(child)
        self.assertEqual(self.store.list()[0]["id"],task)
        self.assertEqual(self.store.db.execute("pragma foreign_key_check").fetchall(), [])

    def test_student_records_and_deterministic_scoring(self):
        for kind in ("completed_topic","learning_history","weakness","career_milestone"):
            self.student.record({"kind":kind,"topic":"Functions","note":"From practice"})
        e = self.student.record({"kind":"assessment","topic":"Arrays","earned":2,"possible":3})
        self.assertEqual(e["details"]["percent"],66.67)
        for bad in [{"earned":5,"possible":3},{"earned":0,"possible":0},{"earned":True,"possible":1}]:
            with self.assertRaises(UniMateError):
                self.student.record({"kind":"assessment","topic":"Arrays",**bad})
        self.assertEqual(len(self.student.history()),5)
        self.assertEqual(self.student.context()["recorded"]["assessment"]["percent"],66.67)

    def test_atomic_task_history_and_idempotency(self):
        t=self.store.add("Lab","2026-12-01",request_id="unique")
        self.store.add("Lab","2026-12-01",request_id="unique")
        self.store.change(t["id"],"2026-12-02")
        self.store.change(t["id"])
        self.store.change(t["id"])
        self.assertEqual([e["details"]["action"] for e in self.student.history("task_history")],
                         ["completed","rescheduled","created"])
        with patch.object(self.student,"append_event",side_effect=sqlite3.OperationalError("unavailable")):
            with self.assertRaises(sqlite3.OperationalError):
                self.store.change(t["id"],"2026-12-03")
            with self.assertRaises(sqlite3.OperationalError):
                self.store.add("Rollback")
        self.assertEqual(len(self.store.list()),1)
        self.assertEqual(self.store.list()[0]["scheduled_date"],"2026-12-02")

    def test_read_requests_cannot_write_and_operands_are_bound(self):
        t = self.store.add("Lab","2026-12-01")
        cases = [
            ("Show my tasks",call("add_task",title="Extra")),
            ("Is task #1 complete?",call("complete_task",task_id=1)),
            ("Do not complete task #1",call("complete_task",task_id=1)),
            ("Explain how to list tasks and add a task",call("add_task",title="a task")),
            ("Summarize these steps, then add a task titled Extra",call("add_task",title="Extra")),
            ("Mark task #1",call("complete_task",task_id=1)),
            ("Create a Python career plan",call("add_task",title="a Python career plan")),
            ("Add two numbers",call("add_task",title="two numbers")),
            ("Add Math",call("add_task",title="English")),
            ("Move task #1 to 2026-12-08",call("move_task",task_id=1,scheduled_date="2026-12-09")),
            ("Add English due 2026-12-05",call("add_task",title="English")),
            ("Add English",call("add_task",title="English",due_date="2026-12-10")),
        ]
        for question, proposal in cases:
            with self.subTest(question=question):
                self.r.responses=[{"tool_calls":[proposal]}]
                with self.assertRaises(UniMateError):
                    self.agent.ask(question)
        self.assertEqual(self.store.list(),[t])

    def test_partial_and_observation_scoped_authorization(self):
        self.r.responses = [{"tool_calls":[call("add_task",title="Lab",scheduled_date="2026-12-07")]},
                            {"content":"No tool available"}]
        answer = self.agent.ask("Add Lab for 2026-12-07, then move it to 2026-12-11.")
        self.assertIn("Partial result",answer)
        self.assertEqual(self.store.list()[0]["scheduled_date"],"2026-12-07")
        self.agent.clear()
        self.r.responses = [{"tool_calls":[call("list_tasks",continue_plan=True)]},
                            {"tool_calls":[call("complete_task",task_id=1)]}]
        self.assertIn("could not finish",self.agent.ask("Mark it complete"))
        self.assertEqual(self.store.list()[0]["status"],"pending")

    def test_career_plan_does_not_request_a_task_write(self):
        self.r.responses = [{"tool_calls":[call("career", language="python", goal="Plan my week")]},
                            {"content":"Practice for 30 minutes."}]
        with patch.object(self.agent.skills.knowledge, "retrieve", return_value=[{"source":"notes","text":"Practice"}]):
            answer = self.agent.ask("Create a one-week Python career plan.")
        self.assertNotIn("Partial result", answer)
        self.assertIn("Practice for 30 minutes", answer)
        self.assertEqual(self.store.list(), [])

    def test_fulfilled_read_is_not_reported_as_partial(self):
        self.r.responses = [{"tool_calls":[call("list_tasks",continue_plan=True)]},
                            {"content":"No further steps are necessary."}]
        answer = self.agent.ask("Show my tasks")
        self.assertEqual(answer, "No matching tasks.")

    def test_personalization_exposes_evidence_not_fake_achievement(self):
        self.student.update_profile({"preferred_language":"python","session_minutes":20})
        self.student.record({"kind":"assessment","topic":"Lists","earned":1,"possible":2})
        self.r.responses=[{"tool_calls":[call("student_summary")]}]
        self.assertIn('"percent": 50',self.agent.ask("Show my recorded progress"))
        self.agent.clear()
        self.assertEqual(len(self.agent.history),0)
        self.assertEqual(self.student.history()[0]["kind"],"assessment")
        self.r.responses=[{"content":"A short plan."}]
        with patch.object(self.agent.skills.knowledge,"retrieve",return_value=[{"source":"python/lists#1","text":"Lists"}]):
            self.agent.skills.execute("career",{"language":"python","goal":"Practice"})
        msg = json.loads(self.r.requests[-1][0][-1]["content"])
        self.assertEqual(msg["student_context"]["profile"]["session_minutes"],20)
        self.assertEqual(self.student.history()[0]["source"],"skill")
        self.assertEqual(self.student.history("completed_topic"),[])
        self.r.responses = [{"content":"A document summary."}]
        self.agent.skills.execute("document", {"question":"Summarize."}, Attachment("a.md","Study notes.","document"))
        self.assertNotIn("student_context", json.loads(self.r.requests[-1][0][-1]["content"]))

    def test_restart_via_real_cli(self):
        env = {**os.environ,"UNIMATE_DATA":str(self.path),"PYTHONUTF8":"1"}
        def cli(*args, payload=None):
            result=subprocess.run([sys.executable,"-m","unimate",*args],cwd=ROOT,env=env,text=True,
                                  input=json.dumps(payload or {}),capture_output=True,timeout=15,check=True)
            return json.loads(result.stdout)
        cli("profile","set",payload=PROFILE)
        g=cli("goals","add",payload=GOAL)
        cli("memory","add",payload={"kind":"study_session","minutes":30,"topic":"Arrays","goal_id":g["id"]})
        self.assertEqual(cli("profile","show")["learning_preferences"],["worked examples"])
        self.assertEqual(cli("memory","list")[0]["goal_id"],g["id"])
        self.assertEqual(cli("goals","show",payload={"id":g["id"]})["title"],GOAL["title"])
        cli("profile","delete")
        self.assertEqual(cli("profile","show"),{})
        self.assertEqual(len(cli("goals","list")),1)

    def test_goal_input_and_event_foreign_keys(self):
        with self.assertRaises(UniMateError):
            student_cli.execute(self.student,"goals","edit",json.dumps({**GOAL,"id":None}))
        with self.assertRaises(UniMateError):
            self.student.record({"kind":"assessment","topic":"T","earned":1,"possible":1,"goal_id":123})
        self.assertEqual(self.student.history(),[])
        self.assertEqual(self.student.goals(),[])
