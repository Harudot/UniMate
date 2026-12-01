import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from unimate.analytics import Analytics
from unimate.runtime import UniMateError
from unimate.store import Store


class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Store(Path(temp.name))
        self.addCleanup(self.store.db.close)
        self.analytics = Analytics(self.store)
        self.today = date(2026, 11, 29)
        self.today_patch = patch.object(self.store.student, "today", return_value=self.today)
        self.today_patch.start()
        self.addCleanup(self.today_patch.stop)

    def event(self, kind, topic, details, recorded_at):
        with self.store.db:
            cursor = self.store.db.execute("INSERT INTO student_events(recorded_at,kind,source,topic,details) VALUES(?,?,?,?,?)",
                (recorded_at, kind, "student", topic, __import__("json").dumps(details)))
        return cursor.lastrowid

    def test_empty_metrics_are_missing_not_zero_and_integrity_holds(self):
        result = self.analytics.report()
        self.assertIsNone(result["tasks"]["completion_rate"])
        self.assertIsNone(result["goals"]["completion_rate"])
        self.assertIsNone(result["assessments"]["average_percent"])
        self.assertEqual(result["activity"]["study_streak_days_ending_today"], 0)
        self.assertEqual(self.store.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertEqual(self.store.db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_tasks_goals_assessments_and_missing_assessment_values(self):
        self.store.add("completed", "2026-11-20")
        self.store.change(1)
        self.store.add("pending overdue", "2026-11-20", "2026-11-28")
        self.store.add("pending due today", "2026-11-29", "2026-11-29")
        self.store.productivity.status(3, "cancelled")
        g1 = self.store.student.save_goal({"title":"Done", "category":"learning", "target_date":"2026-12-01", "criteria":"pass"})
        self.store.student.complete_goal(g1["id"], "evidence")
        self.store.student.save_goal({"title":"Open", "category":"academic", "target_date":"2026-12-02", "criteria":"submit"})
        self.store.student.record({"kind":"assessment", "topic":"python.lists", "earned":4, "possible":5, "date":"2026-11-29"})
        self.store.student.record({"kind":"assessment", "topic":"python.lists", "earned":5, "possible":5, "date":"2026-11-29"})
        self.store.student.record({"kind":"assessment", "topic":"java.types", "earned":0, "possible":2, "date":"2026-11-29"})
        self.event("assessment", "java.types", {"earned":2}, "2026-11-29T10:00:00")
        result = self.analytics.report("2026-11-29", "2026-11-29")
        self.assertEqual(result["tasks"], {"total":3,"completed":1,"pending":1,"overdue_pending":1,"completion_rate":0.3333})
        self.assertEqual(result["goals"], {"total":2,"completed":1,"open":1,"completion_rate":0.5})
        self.assertEqual(result["assessments"]["average_percent"], 60)
        self.assertEqual(result["assessments"]["by_language"]["python"]["average_percent"], 90)
        topics = {x["topic"]:x for x in result["assessments"]["by_topic"]}
        self.assertEqual(topics["python.lists"]["signal"], "strong")
        self.assertEqual(topics["java.types"]["signal"], "limited_evidence")

    def test_activity_boundaries_duplicates_and_streak_as_of_period_end(self):
        self.event("study_session", "Lists", {"minutes":20}, "2026-11-27T23:59:00")
        self.event("study_session", "Lists", {"minutes":20}, "2026-11-28T09:00:00")
        self.event("completed_topic", "Lists", {}, "2026-11-29T00:00:00")
        self.event("learning_history", "lesson", {}, "2026-11-29T12:00:00")
        self.event("study_session", "bad timestamp", {}, "invalid")
        result = self.analytics.report("2026-11-28", "2026-11-29")
        self.assertEqual(result["activity"]["events_by_day"], {"2026-11-28":1,"2026-11-29":1})
        self.assertEqual(result["activity"]["active_days"], 2)
        self.assertEqual(result["activity"]["study_streak_days_ending_today"], 3)
        self.assertEqual(self.analytics.weekly("2026-11-29")["period"], {"start":"2026-11-23","end":"2026-11-29"})
        self.assertEqual(self.analytics.monthly(2026,11)["period"], {"start":"2026-11-01","end":"2026-11-30"})

    def test_weekly_streak_uses_end_date_and_rejects_invalid_boundaries(self):
        self.event("study_session", "x", {}, "2026-11-26T10:00:00")
        self.event("study_session", "x", {}, "2026-11-27T10:00:00")
        historical = self.analytics.weekly("2026-11-27")
        self.assertEqual(historical["activity"]["study_streak_days_ending_today"], 2)
        with self.assertRaises(UniMateError):
            self.analytics.report("2026-11-30", "2026-11-29")
        with self.assertRaises(UniMateError):
            self.analytics.report("2026-02-30", "2026-03-01")
        with self.assertRaises(UniMateError):
            self.analytics.monthly(2026, 13)

    def test_lifetime_ignores_events_after_student_local_today(self):
        self.event("study_session", "future", {}, "2026-11-30T00:01:00")
        result = self.analytics.select("lifetime")
        self.assertEqual(result["period"], {"start":"2026-11-29", "end":"2026-11-29"})
        self.assertEqual(result["activity"]["active_days"], 0)


if __name__ == "__main__":
    unittest.main()
