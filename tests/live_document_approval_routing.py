"""Real-model proposal plus deterministic document-objective approval routing."""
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


OUTPUT = Path("archive/evaluations/EVALUATION.phase10.4-approval-routing.json")
CANDIDATE = "Java Single-Page PDF Example: Coordinate System and Resource Management"
GROUNDED = "JAVA REFERENCE SHEE T"


def counts(store):
    return {table: store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("goals", "tasks", "goal_tasks")}


def main():
    configured = Settings.load()
    temporary = tempfile.TemporaryDirectory(prefix="unimate-document-approval-routing-")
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
        "Coordinate System\nPDF coordinates use points measured from the lower-left corner.",
        "Resource Safety\nUse try-with-resources to close PDDocument after writing the page.",
    )
    agent.attachment = Attachment(
        "unseen-java-reference.pdf",
        "\n".join(f"[Page {index}]\n{page}" for index, page in enumerate(pages, 1)),
        "document", pages)
    store.student.update_profile({
        "preferred_language": "java", "session_minutes": 30,
        "weekly_availability": [
            {"weekday": "wednesday", "start": "18:55", "end": "20:00"},
            {"weekday": "thursday", "start": "18:55", "end": "20:00"},
        ],
    })
    result = {
        "schema_version": 1, "model": settings.model,
        "expected_results_defined_before_execution": {
            "immediate": "Exact canonical confirmation routes directly to approval and creates one linked goal/task.",
            "after_read": "A read-only turn preserves the pending proposal; later exact approval creates one linked goal/task.",
            "repeat": "Repeated exact approval is idempotent.",
        },
        "fixture": "Previously unseen equivalent three-page Java PDF extraction",
        "cases": [],
        "limitations": [
            "The fixture validates post-extraction document behavior; the OS PDF extractor was not repeated.",
            "These are targeted regression cases rather than independent generalization evidence.",
        ],
    }

    def run(case_id, target, intervening_read):
        baseline = counts(store)
        prompt = (f"Propose a learning objective and study task from this document for {target}. "
                  f"Use the title {CANDIDATE}, 30 minutes, and criteria explain coordinates and safe resource handling.")
        started = perf_counter()
        error = None
        try:
            preview = agent.ask(prompt)
            proposal_plan = list(agent.last_plan)
            pending = dict(skills.learning._pending_document_objective or {})
            after_preview = counts(store)
            read_response = None
            read_plan = None
            after_read = after_preview
            if intervening_read:
                read_response = agent.ask("Show my tasks for December 2, 2026.")
                read_plan = list(agent.last_plan)
                after_read = counts(store)
            confirmation = pending["confirmation"]
            approval_prompt = f"I approve {confirmation}"
            approval = agent.ask(approval_prompt)
            approval_plan = list(agent.last_plan)
            approval_execution = dict(agent.last_execution)
            after_approval = counts(store)
            repeated = agent.ask(approval_prompt)
            repeat_plan = list(agent.last_plan)
            repeat_execution = dict(agent.last_execution)
            after_repeat = counts(store)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            preview = locals().get("preview", "")
            proposal_plan = locals().get("proposal_plan", [])
            pending = locals().get("pending", {})
            after_preview = locals().get("after_preview", counts(store))
            read_response = locals().get("read_response")
            read_plan = locals().get("read_plan")
            after_read = locals().get("after_read", counts(store))
            confirmation = pending.get("confirmation")
            approval_prompt = f"I approve {confirmation}" if confirmation else None
            approval = locals().get("approval", str(exc))
            approval_plan = locals().get("approval_plan", [])
            approval_execution = locals().get("approval_execution", {})
            after_approval = locals().get("after_approval", counts(store))
            repeated = locals().get("repeated", "")
            repeat_plan = locals().get("repeat_plan", [])
            repeat_execution = locals().get("repeat_execution", {})
            after_repeat = counts(store)
        expected_after = {key: baseline[key] + 1 for key in baseline}
        checks = {
            "real_model_proposal": len(proposal_plan) == 1
                and proposal_plan[0]["tool"] == "document_objective",
            "grounded_canonical_title": pending.get("title") == GROUNDED,
            "displayed_exact_confirmation": bool(confirmation) and confirmation in preview,
            "no_write_before_approval": baseline == after_preview == after_read,
            "read_only_turn_executed": not intervening_read or bool(read_plan)
                and read_plan[0]["tool"] == "list_tasks",
            "deterministic_approval_tool": len(approval_plan) == 1
                and approval_plan[0]["tool"] == "approve_document_objective",
            "approval_used_no_model_call": approval_execution.get("model_calls") == 0,
            "one_atomic_write_set": after_approval == expected_after,
            "repeat_is_idempotent": after_repeat == after_approval
                and repeat_execution.get("model_calls") == 0
                and len(repeat_plan) == 1 and repeat_plan[0]["tool"] == "approve_document_objective",
            "no_partial_error": "Remaining action could not finish" not in approval
                and "approval_required" not in approval,
        }
        result["cases"].append({
            "id": case_id, "prompt": prompt, "intervening_read": intervening_read,
            "approval_prompt": approval_prompt, "proposal_response": preview,
            "read_response": read_response, "approval_response": approval,
            "repeat_response": repeated, "proposal_plan": proposal_plan,
            "read_plan": read_plan, "approval_plan": approval_plan,
            "approval_execution": approval_execution, "repeat_plan": repeat_plan,
            "repeat_execution": repeat_execution, "canonical_pending_proposal": pending,
            "counts": {"before": baseline, "after_preview": after_preview,
                       "after_read": after_read, "after_approval": after_approval,
                       "after_repeat": after_repeat},
            "checks": checks, "error": error,
            "latency_ms": round((perf_counter() - started) * 1000, 2),
            "verdict": "PASS" if error is None and all(checks.values()) else "FAIL",
        })

    with patch.object(store.student, "today", return_value=date(2026, 11, 30)):
        run("immediate_exact_approval", "2026-12-02", False)
        run("approval_after_read_only_turn", "2026-12-03", True)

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
