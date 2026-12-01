"""Acceptance tests for the scheduler and student approval boundary."""
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from unimate.runtime import UniMateError
from unimate import migrations
from unimate.store import Store
from unimate.student import WEEKDAYS


class ProductivityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.store = Store(self.path)
        self.addCleanup(self.store.db.close)
        self.tasks = self.store.productivity
        self.clock = patch("unimate.productivity.Productivity.cutoff", return_value=("2030-01-07", 480))
        self.clock.start()
        self.addCleanup(self.clock.stop)
        self.store.student.update_profile({
            "weekly_availability":[{"weekday":day,"start":"09:00","end":"13:00"} for day in WEEKDAYS],
            "break_minutes":10,
        })

    def add(self, title, **changes):
        return self.tasks.save(None, {"title":title,"scheduled_date":"2030-01-07",
                                      "estimated_minutes":50, **changes})

    def test_four_hour_demo_prioritizes_deadline_and_persists_after_approval(self):
        python = self.add("Python assignment", due_date="2030-01-09", priority="urgent", estimated_minutes=100)
        java = self.add("Java exam prep", due_date="2030-01-08", estimated_minutes=120)
        preview = self.tasks.propose("2030-01-07")
        self.assertEqual(preview["available_minutes"], {"2030-01-07":240})
        self.assertEqual([(b["id"], b["start"], b["end"], b["break_until"]) for b in preview["blocks"]],
                         [(java["id"],"09:00","11:00","11:10"),(python["id"],"11:10","12:50","13:00")])
        self.assertIsNone(self.tasks.row(java["id"])["start_minute"])
        self.assertEqual(preview["conflicts"], [])
        another = Store(self.path)
        try:
            another.productivity.apply(preview["proposal_id"])
            self.assertEqual(another.productivity.display(another.productivity.row(java["id"]))["start"],"09:00")
            self.assertTrue(another.productivity.apply(preview["proposal_id"])["already_applied"])
        finally:
            another.db.close()

    def test_dependencies_fixed_commitment_and_insufficient_time(self):
        self.store.student.update_profile({"fixed_commitments":[
            {"date":"2030-01-07","start":"10:00","end":"11:00","title":"Class"}]})
        foundation = self.add("Read notes")
        dependent = self.add("Practice problems",due_date="2030-01-07",dependencies=[foundation["id"]])
        too_long = self.add("Large task",estimated_minutes=180)
        result = self.tasks.propose("2030-01-07")
        self.assertEqual(result["available_minutes"]["2030-01-07"], 180)
        self.assertEqual([(b["id"],b["start"]) for b in result["blocks"]],
                         [(foundation["id"],"09:00"),(dependent["id"],"11:00")])
        self.assertEqual([b["id"] for b in result["unscheduled"]],[too_long["id"]])
        self.assertIn("split the task",result["unscheduled"][0]["reason"])
        with self.assertRaisesRegex(UniMateError,"cycle"):
            self.tasks.save(foundation["id"],{"dependencies":[dependent["id"]]})
        with self.assertRaisesRegex(UniMateError,"prerequisite"):
            self.tasks.status(dependent["id"],"completed")

    def test_conflicts_manual_move_and_replanning(self):
        task = self.add("Read notes",start="09:00",end="09:50",break_after=10)
        with self.assertRaisesRegex(UniMateError,"overlap"):
            self.add("Collision",start="09:55",end="10:20")
        with self.assertRaisesRegex(UniMateError,"outside availability"):
            self.add("Too early",start="08:40",end="09:20")
        urgent = self.add("Unexpected assignment",due_date="2030-01-07")
        plan = self.tasks.propose("2030-01-07",replan=True,after="08:30")
        self.assertEqual([b["id"] for b in plan["blocks"]],[urgent["id"],task["id"]])
        self.tasks.apply(plan["proposal_id"])
        self.assertEqual(self.tasks.row(task["id"])["start_minute"],600)
        self.store.change(task["id"],"2030-01-08")
        self.assertIsNone(self.tasks.row(task["id"])["start_minute"])
        self.assertEqual(self.tasks.issues(),set())

    def test_workload_balancing_and_stale_proposal(self):
        self.store.student.update_profile({"daily_workload_minutes":50,"available_study_hours":2})
        for name in ("One","Two","Three"):
            self.add(name)
        preview = self.tasks.propose("2030-01-07",7)
        self.assertEqual([b["scheduled_date"] for b in preview["blocks"]],["2030-01-07","2030-01-08"])
        self.assertEqual(len(preview["unscheduled"]),1)
        self.store.student.update_profile({"break_minutes":15})
        with self.assertRaisesRegex(UniMateError,"fresh proposal"):
            self.tasks.apply(preview["proposal_id"])

    def test_delay_moves_future_blocks_and_honors_priority_for_same_deadline(self):
        old = self.add("Previously planned", start="09:00", end="09:50", due_date="2030-01-07")
        urgent = self.add("Unexpected work", due_date="2030-01-07", priority="high")
        preview = self.tasks.propose("2030-01-07", replan=True, after="10:00")
        self.assertEqual([(t["id"], t["start"]) for t in preview["blocks"]],
                         [(urgent["id"], "10:00"), (old["id"], "11:00")])

    def test_recurrence_completion_cancellation_and_confirmed_deletion(self):
        with patch.object(self.store.student,"today",return_value=date(2030,1,7)):
            root = self.add("Study", recurrence="daily",due_date="2030-01-07")
            first, second = self.tasks.expand("2030-01-09")["created_task_ids"]
            self.assertEqual(self.tasks.expand("2030-01-09")["created_task_ids"],[])
            self.assertEqual(self.tasks.row(first)["due_date"],"2030-01-08")
            self.tasks.status(first,"completed",actual=35)
            self.assertEqual(self.tasks.row(first)["actual_minutes"],35)
            self.tasks.status(second,"cancelled")
            with self.assertRaises(UniMateError):
                self.tasks.delete(second,None)
            self.tasks.delete(second,f"DELETE {second}")
            self.assertEqual(self.tasks.expand("2030-01-09")["created_task_ids"],[])
        with patch.object(self.store.student,"today",return_value=date(2030,1,8)):
            self.assertTrue(self.tasks.display(self.tasks.row(root["id"]))["overdue"])
        self.assertEqual(self.store.db.execute("PRAGMA foreign_key_check").fetchall(),[])

    def test_apply_rolls_back_entire_proposal(self):
        first = self.add("First")
        self.add("Second")
        preview = self.tasks.propose("2030-01-07")
        original = self.tasks.log
        def fail_last(task, action):
            if task["id"] != first["id"]:
                raise sqlite3.OperationalError("Simulated failure")
            original(task, action)
        with patch.object(self.tasks,"log",side_effect=fail_last), self.assertRaises(sqlite3.OperationalError):
            self.tasks.apply(preview["proposal_id"])
        self.assertIsNone(self.tasks.row(first["id"])["start_minute"])
        self.assertEqual(self.tasks.apply(preview["proposal_id"])["scheduled_count"],2)


class SchedulingMigrationTests(unittest.TestCase):
    def test_upgrade_version_two_keeps_student_records_and_links(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            db = sqlite3.connect(path / "unimate.sqlite3")
            try:
                with db:
                    for statement in migrations.BASE + migrations.UPGRADE:
                        db.execute(statement)
                    db.execute("INSERT INTO tasks(id,title,scheduled_date) VALUES(3,'Study','2030-01-07')")
                    db.execute("INSERT INTO student_profile VALUES(1,?)", ('{"break_minutes":10}',))
                    db.execute("""INSERT INTO goals(id,title,category,cadence,target_date,criteria)
                                  VALUES(8,'Classes','academic','weekly','2030-01-07','Attend class')""")
                    db.execute("INSERT INTO goal_tasks VALUES(8,3)")
                    db.execute("""INSERT INTO student_events(kind,source,topic,details,goal_id,task_id)
                                  VALUES('study_session','student','Practice','{"minutes":20}',8,3)""")
                    db.execute("PRAGMA user_version=2")
            finally:
                db.close()
            store = Store(path)
            try:
                self.assertEqual(store.student.profile(),{"break_minutes":10})
                self.assertEqual(store.student.goal(8)["task_ids"],[3])
                self.assertEqual(store.student.history()[0]["details"],{"minutes":20})
                self.assertEqual(store.productivity.row(3)["priority"],"normal")
                self.assertEqual(store.db.execute("PRAGMA foreign_key_check").fetchall(),[])
                self.assertEqual(store.db.execute("PRAGMA user_version").fetchone()[0], migrations.VERSION)
            finally:
                store.db.close()
