"""Small real-Ollama Phase 7 acceptance. Run: python -B -m tests.live_analytics_acceptance."""
import json
import hashlib
import tempfile
from datetime import date
from pathlib import Path
from unittest.mock import patch

from unimate.agent import Agent
from unimate.knowledge import Knowledge
from unimate.runtime import Ollama, Settings
from unimate.skills import Skills
from unimate.store import Store


def counts(db):
    tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    snapshot = {}
    for name in tables:
        rows = [tuple(row) for row in db.execute(f'SELECT * FROM "{name}" ORDER BY rowid')]
        encoded = json.dumps(rows, ensure_ascii=False, default=str, sort_keys=True).encode()
        snapshot[name] = {"rows": len(rows), "sha256": hashlib.sha256(encoded).hexdigest()}
    return snapshot


def main():
    configured = Settings.load()
    primary_tmp = tempfile.TemporaryDirectory(prefix="unimate-phase7-live-")
    empty_tmp = tempfile.TemporaryDirectory(prefix="unimate-phase7-empty-")
    live_settings = Settings(Path(primary_tmp.name), configured.url,
                             configured.model, configured.embedding, configured.timeout)
    runtime = Ollama(live_settings)
    if live_settings.model not in runtime.models():
        raise RuntimeError(f"Configured live model is unavailable: {live_settings.model}")
    results = {"schema_version": 1, "model": live_settings.model,
               "data_isolation": "temporary isolated SQLite directory", "cases": [], "database_mutations": {}}
    store = Store(live_settings.data)
    try:
        skills = Skills(store, Knowledge(store, runtime), runtime)
        with patch.object(store.student, "today", return_value=date(2026, 11, 29)):
            store.add("Completed Java lab", "2026-11-27", "2026-11-28")
            store.change(1)
            store.add("Pending Java revision", "2026-11-29", "2026-11-28")
            store.add("Pending Python practice", "2026-11-29", "2026-12-02")
            for earned, possible, day in ((1, 4, "2026-11-27"), (2, 4, "2026-11-29")):
                store.student.record({"kind": "assessment", "topic": "java.inheritance",
                                      "earned": earned, "possible": possible, "date": day})
            with store.db:
                assessment_ids = [r[0] for r in store.db.execute("SELECT id FROM student_events WHERE kind='assessment' ORDER BY id")]
                for event_id, timestamp in zip(assessment_ids, ("2026-11-27T10:00:00", "2026-11-29T10:00:00")):
                    store.db.execute("UPDATE student_events SET recorded_at=? WHERE id=?", (timestamp, event_id))
                store.db.execute("UPDATE student_events SET recorded_at='2026-11-27T12:00:00' WHERE kind='task_history' AND json_extract(details,'$.action')='completed'")
            goal1 = store.student.save_goal({"title": "Improve Java", "category": "learning",
                "cadence": "once", "target_date": "2026-12-15", "criteria": "Pass assessment"})
            store.student.save_goal({"title": "Practice Python", "category": "learning",
                "cadence": "weekly", "target_date": "2026-12-15", "criteria": "Complete practice"})
            with store.db:
                store.db.execute("UPDATE goals SET completed_at='2026-11-28 12:00:00', evidence='fixture' WHERE id=?", (goal1["id"],))
            expected = {
                "weekly": {"period": ["2026-11-23", "2026-11-29"], "active_days": 2,
                           "assessment_count": 2, "assessment_average_percent": 37.5,
                           "completed_tasks_lifetime": 1, "pending_tasks_lifetime": 2,
                           "overdue_pending_lifetime": 1},
                "monthly_tasks": {"period_completed_tasks": 1, "lifetime_completion": "1/3", "rate_percent": 33.3},
                "weakness": {"topic": "java.inheritance", "attempts": 2, "average_percent": 37.5, "signal": "weak"},
                "recommendation": {"evidence": "java.inheritance", "expected_prerequisite_guidance": True},
                "goals": {"completed": 1, "total": 2, "completion_rate_percent": 50.0},
            }
            week_actual = skills.analytics.weekly("2026-11-29")
            month_actual = skills.analytics.monthly(2026, 11)
            for k, v in expected["weekly"].items():
                if k == "period":
                    assert [week_actual["period"]["start"], week_actual["period"]["end"]] == v
                elif k == "active_days":
                    assert week_actual["activity"]["active_days"] == v
                elif k.startswith("assessment_"):
                    metric = "assessment_count" if k == "assessment_count" else "assessment_average_percent"
                    assert week_actual["period_metrics"][metric] == v
                else:
                    metric = {"completed_tasks_lifetime": "completed", "pending_tasks_lifetime": "pending",
                              "overdue_pending_lifetime": "overdue_pending"}[k]
                    assert week_actual["tasks"][metric] == v
            assert month_actual["period_metrics"]["completed_tasks"] == expected["monthly_tasks"]["period_completed_tasks"]
            assert month_actual["tasks"]["total"] == 3 and month_actual["tasks"]["completion_rate"] == 0.3333
            weak = next(x for x in week_actual["assessments"]["by_topic"] if x["topic"] == "java.inheritance")
            assert all(weak[k] == v for k, v in expected["weakness"].items())
            assert week_actual["goals"]["completed"] == 1 and week_actual["goals"]["total"] == 2

            prompts = [
                ("weekly", "Show my weekly study progress.", expected["weekly"], ["weekly period 2026-11-23 to 2026-11-29", "Lifetime tasks: 1/3 completed (33.3%)", "Period assessments: 2; average: 37.50%", "Measured weak topics: java.inheritance"]),
                ("task_completion", "How many tasks have I completed this month?", expected["monthly_tasks"], ["Period task completions: 1", "Lifetime tasks: 1/3 completed (33.3%)"]),
                ("weak_topic", "What are my weakest Java topics?", expected["weakness"], ["Measured weak topics: java.inheritance"]),
                ("personalized_recommendation", "Recommend my next Java topic using my recorded assessment results and curriculum prerequisites.", expected["recommendation"], ["java.types", "java.inheritance"]),
                ("goal_progress", "Use student analytics to report my completed and open goal progress.", expected["goals"], ["Lifetime goals: 1/2 completed (50.0%)", "Period completions: 1"]),
            ]
            for case_id, prompt, facts, anchors in prompts:
                before = counts(store.db)
                agent = Agent(skills)
                response = agent.ask(prompt)
                after = counts(store.db)
                unchanged = before == after
                results["database_mutations"][case_id] = {"before": before, "after": after, "unchanged": unchanged}
                results["cases"].append({"id": case_id, "prompt": prompt, "expected": facts,
                    "calculated_from_isolated_database": True, "actual_response": response,
                    "actual_metrics": ({"period": week_actual["period"], "tasks": week_actual["tasks"],
                        "period_metrics": week_actual["period_metrics"], "activity": week_actual["activity"],
                        "goals": week_actual["goals"], "weak_java_topics": [x for x in week_actual["assessments"]["by_topic"] if x["topic"].startswith("java.")]}
                        if case_id in ("weekly", "weak_topic", "personalized_recommendation", "goal_progress")
                        else {"period": month_actual["period"], "tasks": month_actual["tasks"], "period_metrics": month_actual["period_metrics"]}),
                    "verdict": "PASS" if all(anchor.lower() in response.lower() for anchor in anchors) and unchanged else "FAIL",
                    "verifiable_anchors": anchors})
    finally:
        store.db.close()

    empty_dir = Path(empty_tmp.name)
    empty_settings = Settings(empty_dir, configured.url, configured.model, configured.embedding, configured.timeout)
    empty_store = Store(empty_dir)
    try:
        empty_skills = Skills(empty_store, Knowledge(empty_store, runtime), runtime)
        empty_agent = Agent(empty_skills)
        with patch.object(empty_store.student, "today", return_value=date(2026, 11, 29)):
            before = counts(empty_store.db)
            response = empty_agent.ask("Show my weekly study progress.")
            after = counts(empty_store.db)
            ok = "insufficient data" in response.lower() and before == after
            results["database_mutations"]["empty_history"] = {"before": before, "after": after, "unchanged": before == after}
            results["cases"].append({"id": "empty_student_history", "prompt": "Show my weekly study progress.",
                "expected": {"tasks": "0/0; insufficient data", "goals": "0/0; insufficient data", "assessment": "insufficient data"},
                "actual_response": response, "verdict": "PASS" if ok else "FAIL",
                "verifiable_anchor": "insufficient data"})
    finally:
        empty_store.db.close()
    results["case_count"] = len(results["cases"])
    results["verdict"] = "PASS" if all(c["verdict"] == "PASS" for c in results["cases"]) else "FAIL"
    output = Path("archive/evaluations/EVALUATION.phase7.json")
    output.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    primary_tmp.cleanup()
    empty_tmp.cleanup()
    print(json.dumps({"output": str(output), "model": results["model"], "case_count": results["case_count"],
                      "verdict": results["verdict"], "database_unchanged": all(v["unchanged"] for v in results["database_mutations"].values())}, indent=2))
    if results["verdict"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
