"""Real-model acceptance for grounded document-objective confirmation consistency."""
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


OUTPUT = Path("archive/evaluations/EVALUATION.phase10.4-objective-confirmation.json")
CANDIDATE = "Java Single-Page PDF Example: Coordinate System and Resource Management"
GROUNDED = "JAVA REFERENCE SHEE T"
TARGET = "2026-12-02"
CONFIRMATION = f"CREATE {GROUNDED} ON {TARGET}"
EXPECTED = {
    "proposal": "Unsupported candidate is replaced by the document-grounded title; no protected write occurs.",
    "approval": "The exact displayed grounded confirmation creates one canonical linked goal/task atomically.",
}


def counts(store):
    return {table: store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("tasks", "goals", "goal_tasks")}


def main():
    configured = Settings.load()
    temporary = tempfile.TemporaryDirectory(prefix="unimate-document-confirmation-")
    settings = Settings(Path(temporary.name), configured.url, configured.model, configured.embedding,
                        configured.timeout, configured.context_length)
    runtime = Ollama(settings)
    if settings.model not in runtime.models():
        raise SystemExit(f"Configured model unavailable: {settings.model}")
    store = Store(settings.data)
    skills = Skills(store, Knowledge(store, runtime), runtime)
    agent = Agent(skills)
    pages = (
        "JAVA REFERENCE SHEE T\nJava Single-Page PDF Example",
        "Coordinate System\nPDF coordinates begin at the lower-left corner and use points.",
        "Resource Safety\nUse try-with-resources to close PDDocument after writing the page.",
    )
    agent.attachment = Attachment(
        "unseen-java-reference.pdf",
        "\n".join(f"[Page {index}]\n{page}" for index, page in enumerate(pages, 1)),
        "document", pages)
    store.student.update_profile({
        "preferred_language": "java", "session_minutes": 30,
        "weekly_availability": [{"weekday": "wednesday", "start": "18:55", "end": "20:00"}],
    })
    result = {
        "schema_version": 1, "model": settings.model,
        "fixture": "Previously unseen equivalent three-page Java PDF extraction",
        "expected_results_defined_before_execution": EXPECTED,
        "cases": [],
        "limitations": [
            "The fixture verifies post-extraction page content; the operating-system PDF extractor was not repeated.",
            "This is a regression case, not independent generalization evidence.",
        ],
    }
    before = counts(store)
    prompt = ("Propose a learning objective and study task based on this document for December 2, 2026. "
              f"Use the title {CANDIDATE}, 30 minutes, and criteria explain coordinates and safe resource handling.")
    started = perf_counter()
    error = None
    try:
        with patch.object(store.student, "today", return_value=date(2026, 11, 30)):
            preview = agent.ask(prompt)
            after_preview = counts(store)
            pending = dict(skills.learning._pending_document_objective or {})
            proposal_plan = list(agent.last_plan)
            approval = agent.ask(f"I approve {CONFIRMATION}")
            after_approval = counts(store)
        goal = store.student.goals()[0] if store.student.goals() else None
        task = store.list()[0] if store.list() else None
        task_details = dict(store.productivity.row(task["id"])) if task else None
    except Exception as exc:
        preview = locals().get("preview", "")
        approval = str(exc)
        after_preview = locals().get("after_preview", counts(store))
        after_approval = counts(store)
        pending, goal, task, task_details = locals().get("pending", {}), None, None, None
        proposal_plan = locals().get("proposal_plan", [])
        error = f"{type(exc).__name__}: {exc}"
    checks = {
        "candidate_replaced": pending.get("title") == GROUNDED,
        "displayed_confirmation_matches_canonical": CONFIRMATION in preview
            and pending.get("confirmation") == CONFIRMATION,
        "no_write_before_approval": before == after_preview,
        "approval_completed": error is None and after_approval == {"tasks": 1, "goals": 1, "goal_tasks": 1},
        "canonical_goal": bool(goal) and goal["title"] == GROUNDED,
        "canonical_task": bool(task) and task["title"] == f"Study objective: {GROUNDED}"
            and task["scheduled_date"] == TARGET and task_details["estimated_minutes"] == 30,
        "schedule_revalidated": bool(task_details)
            and task_details["start_minute"] == 18 * 60 + 55
            and task_details["end_minute"] == 19 * 60 + 25,
        "linked": bool(goal and task) and goal["task_ids"] == [task["id"]],
        "no_follow_up_error": "Remaining action could not finish" not in approval,
    }
    result["cases"].append({
        "id": "grounded_title_then_exact_approval", "prompt": prompt,
        "approval_prompt": f"I approve {CONFIRMATION}", "expected": EXPECTED,
        "proposal_response": preview, "approval_response": approval,
        "proposal_plan": proposal_plan,
        "final_plan": agent.last_plan, "final_execution": agent.last_execution,
        "canonical_pending_proposal": pending, "before": before,
        "after_preview": after_preview, "after_approval": after_approval,
        "persisted_goal": goal, "persisted_task": task,
        "persisted_task_details": task_details, "checks": checks,
        "error": error, "latency_ms": round((perf_counter() - started) * 1000, 2),
        "verdict": "PASS" if error is None and all(checks.values()) else "FAIL",
    })
    result["summary"] = {"passed": int(result["cases"][0]["verdict"] == "PASS"), "count": 1}
    result["verdict"] = result["cases"][0]["verdict"]
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    store.db.close()
    temporary.cleanup()
    print(json.dumps({"artifact": str(OUTPUT), "verdict": result["verdict"],
                      "summary": result["summary"],
                      "latency_ms": result["cases"][0]["latency_ms"]}, indent=2))
    if result["verdict"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
