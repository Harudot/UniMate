import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from tests.test_app import FakeRuntime, call, ROOT
from unimate.agent import Agent
from unimate.knowledge import Knowledge
from unimate.runtime import UniMateError
from unimate.skills import Skills
from unimate.store import Store


class AnalyticsIntegrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.store = Store(self.path)
        self.addCleanup(self.store.db.close)
        self.runtime = FakeRuntime()
        self.skills = Skills(self.store, Knowledge(self.store,self.runtime), self.runtime)
        self.agent = Agent(self.skills)
        self.today = patch.object(self.store.student,"today",return_value=date(2026,11,29))
        self.today.start(); self.addCleanup(self.today.stop)

    def assessment(self, topic, earned, possible, timestamp):
        with self.store.db:
            self.store.db.execute("INSERT INTO student_events(recorded_at,kind,source,topic,details) VALUES(?,?,?,?,?)",
                (timestamp,"assessment","student",topic,json.dumps({"earned":earned,"possible":possible})))

    def test_read_only_report_labels_numbers_and_weak_recommendation(self):
        self.store.add("Overdue", "2026-11-20", "2026-11-28")
        self.store.add("Done", "2026-11-28")
        self.store.change(2)
        self.assessment("java.inheritance",0,2,"2026-11-28T10:00:00")
        self.assessment("java.inheritance",1,2,"2026-11-29T10:00:00")
        before = tuple(self.store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                       for table in ("tasks","goals","student_events"))
        text = self.skills.execute("student_analytics", {"period":"weekly","end":"2026-11-29",
                                   "language":"java","focus":"overview"})
        after = tuple(self.store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                      for table in ("tasks","goals","student_events"))
        self.assertEqual(before,after)
        self.assertIn("weekly period 2026-11-23 to 2026-11-29",text)
        self.assertIn("Lifetime tasks: 1/2 completed (50.0%)",text)
        self.assertIn("Measured weak topics: java.inheritance",text)
        self.assertIn("Java types",text)
        self.assertIn("Java classes and objects",text)
        self.assertIn("Recommendations (derived from recorded evidence)",text)

    def test_empty_invalid_and_agent_intent_routing(self):
        empty = self.skills.execute("student_analytics", {"period":"monthly","year":2026,"month":11})
        self.assertIn("Lifetime tasks: 0/0 completed (insufficient data)",empty)
        self.assertIn("Lifetime goals: 0/0 completed (insufficient data)",empty)
        with self.assertRaises(UniMateError):
            self.skills.execute("student_analytics", {"period":"custom","start":"bad","end":"2026-11-29"})
        self.runtime.responses=[{"tool_calls":[call("student_analytics",period="weekly",end="2026-11-29",focus="learning")]}]
        answer=self.agent.ask("Show my weekly study progress.")
        self.assertIn("Period learning activity",answer)
        request_tools=self.runtime.requests[0][1]
        self.assertTrue(any(t["function"]["name"]=="student_analytics" for t in request_tools))

    def test_monthly_period_metrics_are_separate_from_lifetime(self):
        self.store.add("November task", "2026-11-10")
        self.store.change(1)
        self.store.add("October task", "2026-10-10")
        self.store.change(2)
        with self.store.db:
            self.store.db.execute("UPDATE student_events SET recorded_at='2026-11-15T12:00:00' WHERE kind='task_history' AND task_id=1 AND json_extract(details,'$.action')='completed'")
            self.store.db.execute("UPDATE student_events SET recorded_at='2026-10-15T12:00:00' WHERE kind='task_history' AND task_id=2 AND json_extract(details,'$.action')='completed'")
        self.assessment("python.lists",2,2,"2026-11-20T10:00:00")
        self.assessment("python.lists",1,2,"2026-10-20T10:00:00")
        text=self.skills.execute("student_analytics",{"period":"monthly","year":2026,"month":11,"focus":"overview"})
        self.assertIn("monthly period 2026-11-01 to 2026-11-30",text)
        self.assertIn("Lifetime tasks: 2/2 completed (100.0%)",text)
        self.assertIn("Period task completions: 1",text)
        self.assertIn("Lifetime All-language assessments: 2; average: 75.00%",text)
        self.assertIn("Period assessments: 1; average: 100.00%",text)
        self.assertEqual(len(self.skills.execute("list_tasks",{})),2)
        with self.assertRaises(UniMateError):
            self.skills.execute("student_analytics",{"period":"custom","start":"2026-12-01","end":"2026-11-30"})

    def test_cli_smoke(self):
        env={**os.environ,"UNIMATE_DATA":str(self.path),"PYTHONUTF8":"1"}
        result=subprocess.run([sys.executable,"-B","-m","unimate","analytics","--period","weekly",
                               "--end","2026-11-29","--focus","tasks"],cwd=ROOT,env=env,
                              text=True,capture_output=True,timeout=15,check=True)
        self.assertIn("Lifetime tasks:",result.stdout)
        self.assertIn("Period task completions:",result.stdout)


if __name__ == "__main__":
    unittest.main()
