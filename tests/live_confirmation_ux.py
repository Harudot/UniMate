"""Real-model proposals with deterministic flexible approval UX."""
import json
import tempfile
from datetime import date
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from unimate.agent import Agent
from unimate.attachments import Attachment
from unimate.knowledge import Knowledge
from unimate.runtime import Ollama, Settings
from unimate.skills import Skills
from unimate.store import Store


OUTPUT = Path("archive/evaluations/EVALUATION.phase10.4-confirmation-ux-reviewed.json")


def counts(store):
    return {table: store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("goals", "tasks", "goal_tasks")}


def main():
    configured = Settings.load()
    temporary = tempfile.TemporaryDirectory(prefix="unimate-confirmation-ux-")
    settings = Settings(Path(temporary.name), configured.url, configured.model, configured.embedding,
                        configured.timeout, configured.context_length)
    runtime = Ollama(settings)
    if settings.model not in runtime.models():
        raise SystemExit(f"Configured model unavailable: {settings.model}")
    store = Store(settings.data)
    skills = Skills(store, Knowledge(store, runtime), runtime)
    agent = Agent(skills)
    pages = ("JAVA REFERENCE SHEET\nJava inheritance uses a superclass and subclass.",
             "Overriding\nA subclass may override an inherited instance method.")
    agent.attachment = Attachment("unseen-java-notes.pdf",
        "\n".join(f"[Page {index}]\n{page}" for index, page in enumerate(pages, 1)),
        "document", pages)
    store.student.update_profile({"preferred_language": "java", "session_minutes": 30,
        "weekly_availability": [
            {"weekday": "wednesday", "start": "09:00", "end": "12:00"},
            {"weekday": "thursday", "start": "09:00", "end": "12:00"},
            {"weekday": "friday", "start": "09:00", "end": "12:00"}]})
    result = {"schema_version": 1, "model": settings.model,
        "expected_results_defined_before_execution": {
            "document": "Real-model proposal followed by unambiguous short approval creates one linked goal/task.",
            "career": "Real-model career proposal followed by short approval creates canonical milestone, goal and task.",
            "schedule": "Real-model schedule proposal followed by short approval applies its existing schedule atomically.",
            "all": "Approval turns use zero model calls and exact repeated confirmation is idempotent."},
        "fixture": "Isolated student database and unseen-equivalent two-page Java PDF extraction",
        "cases": [], "limitations": [
            "PDF extraction itself was not repeated; the fixture begins with page-preserving extracted text.",
            "This targeted three-case run is regression evidence, not exhaustive language-variant coverage."]}

    def record(case_id, prompt, short_approval, expected_delta, setup=None, postcheck=None):
        if setup:
            setup()
        before = counts(store)
        started = perf_counter()
        error = None
        try:
            preview = agent.ask(prompt)
            proposal_plan = list(agent.last_plan)
            after_preview = counts(store)
            active = [proposal for proposal in [
                skills.learning.pending_document_approval(), skills.career.pending_career_approval(),
                *agent._pending_schedule_approvals.values()] if proposal is not None
                and (proposal["kind"], proposal["confirmation"]) not in agent._approved_proposals]
            confirmation = active[0]["confirmation"] if len(active) == 1 else None
            approved = agent.ask(short_approval)
            approval_plan = list(agent.last_plan)
            approval_execution = dict(agent.last_execution)
            after_approval = counts(store)
            repeated = agent.ask("I approve " + confirmation.lower())
            repeat_execution = dict(agent.last_execution)
            after_repeat = counts(store)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            preview = locals().get("preview", "")
            proposal_plan = locals().get("proposal_plan", [])
            after_preview = locals().get("after_preview", counts(store))
            confirmation = locals().get("confirmation")
            approved = locals().get("approved", str(exc))
            approval_plan = locals().get("approval_plan", [])
            approval_execution = locals().get("approval_execution", {})
            after_approval = locals().get("after_approval", counts(store))
            repeated = locals().get("repeated", "")
            repeat_execution = locals().get("repeat_execution", {})
            after_repeat = counts(store)
        expected_after = {key: before[key] + expected_delta.get(key, 0) for key in before}
        checks = {"one_real_model_proposal": len(proposal_plan) == 1,
                  "single_unambiguous_pending": confirmation is not None,
                  "preview_did_not_create_student_records": after_preview == before,
                  "expected_database_effect": after_approval == expected_after,
                  "deterministic_protected_action": len(approval_plan) == 1
                      and approval_execution.get("model_calls") == 0,
                  "repeat_idempotent": after_repeat == after_approval
                      and repeat_execution.get("model_calls") == 0,
                  "no_partial_error": "Remaining action could not finish" not in approved}
        if postcheck:
            checks.update(postcheck())
        result["cases"].append({"id": case_id, "prompt": prompt,
            "short_approval": short_approval, "canonical_confirmation": confirmation,
            "proposal_response": preview, "approval_response": approved,
            "repeat_response": repeated, "proposal_plan": proposal_plan,
            "approval_plan": approval_plan, "approval_execution": approval_execution,
            "counts": {"before": before, "after_preview": after_preview,
                       "after_approval": after_approval, "after_repeat": after_repeat},
            "checks": checks, "error": error,
            "latency_ms": round((perf_counter() - started) * 1000, 2),
            "verdict": "PASS" if error is None and all(checks.values()) else "FAIL"})
        # Each case evaluates a new top-level request. Keep canonical proposal
        # state, but avoid carrying unrelated long rendered responses into the
        # next real-model planner request.
        agent.history.clear()

    with patch.object(store.student, "today", return_value=date(2026, 11, 30)):
        record("document_short_approval",
            "Propose a Java inheritance learning objective and study task from this document for 2026-12-02, 30 minutes.",
            "yes, approve it", {"goals": 1, "tasks": 1, "goal_tasks": 1},
            postcheck=lambda: {"document_tool": agent.last_plan[0]["tool"] == "approve_document_objective"})
        record("career_short_approval",
            "Propose a Java developer career milestone and practice task for 2026-12-03, 30 minutes.",
            "confirm", {"goals": 2, "tasks": 1, "goal_tasks": 2},
            postcheck=lambda: {"career_records_present": len(store.student.goals()) == 3})

        schedule_task = {}
        def schedule_setup():
            schedule_task["row"] = store.productivity.save(None, {
                "title": "Prepare Java exam", "scheduled_date": "2026-12-04",
                "due_date": "2026-12-04", "estimated_minutes": 30})
        record("schedule_short_approval", "Propose my schedule for December 4, 2026.",
            "approve", {"goals": 0, "tasks": 0, "goal_tasks": 0}, setup=schedule_setup,
            postcheck=lambda: {"schedule_applied":
                store.productivity.row(schedule_task["row"]["id"])["start_minute"] is not None})

    result["summary"] = {"passed": sum(case["verdict"] == "PASS" for case in result["cases"]),
                         "count": len(result["cases"])}
    result["verdict"] = "PASS" if result["summary"]["passed"] == result["summary"]["count"] else "FAIL"
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    store.db.close()
    temporary.cleanup()
    print(json.dumps({"artifact": str(OUTPUT), "verdict": result["verdict"],
        "summary": result["summary"],
        "latencies_ms": {case["id"]: case["latency_ms"] for case in result["cases"]}}, indent=2))
    if result["verdict"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
