"""Real-model regression for the three Phase 10.4 document runtime defects."""
import json
import re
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

OUTPUT = Path("archive/evaluations/EVALUATION.phase10.4.json")
EXPECTED = [
    {"id": "summary", "expected": "One complete grounded summary with no partial-result suffix."},
    {"id": "practice_five", "expected": "Exactly five grounded practice questions; malformed dependencies recover at most once."},
    {"id": "objective_proposal", "expected": "A document-supported objective proposal for 2026-12-03 with no write before approval."},
]


def protected(store):
    return {table: store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("tasks", "goals", "goal_tasks")}


def main():
    configured = Settings.load()
    temp = tempfile.TemporaryDirectory(prefix="unimate-phase10-document-")
    settings = Settings(Path(temp.name), configured.url, configured.model, configured.embedding,
                        configured.timeout, configured.context_length)
    runtime = Ollama(settings)
    if settings.model not in runtime.models():
        raise SystemExit(f"Configured model unavailable: {settings.model}")
    store = Store(settings.data)
    result = {"schema_version": 1, "model": settings.model,
              "fixture": "Previously unseen equivalent three-page Java academic document",
              "expected_results_defined_before_execution": EXPECTED, "cases": [],
              "limitations": ["Equivalent in-memory page fixture tests post-extraction behavior; Poppler extraction was not repeated."]}
    pages = (
        "Apache PDFBox for Java PDF Processing\nPDDocument loads an existing PDF and saves changes.",
        "Text Extraction\nPDFTextStripper extracts text in page order from a PDDocument.",
        "Resource Safety\nUse Java try-with-resources so PDDocument is closed even when processing fails.",
    )
    document = Attachment("unseen-pdfbox-lecture.pdf",
        "\n".join(f"[Page {index}]\n{page}" for index, page in enumerate(pages, 1)),
        "document", pages)
    agent = Agent(Skills(store, Knowledge(store, runtime), runtime))
    agent.attachment = document
    store.student.update_profile({"preferred_language": "java", "session_minutes": 30,
        "weekly_availability": [{"weekday": "thursday", "start": "09:00", "end": "12:00"}]})

    def run(case_id, prompt, checker):
        before = protected(store)
        started = perf_counter()
        try:
            response = agent.ask(prompt)
            error = None
        except Exception as exc:
            response, error = str(exc), type(exc).__name__
        after = protected(store)
        checks = checker(response, before, after, agent)
        case = {"id": case_id, "prompt": prompt,
                "expected": next(item["expected"] for item in EXPECTED if item["id"] == case_id),
                "actual_response": response, "error": error, "plan": agent.last_plan,
                "execution": agent.last_execution, "protected_before": before, "protected_after": after,
                "latency_ms": round((perf_counter() - started) * 1000, 2), "checks": checks,
                "verdict": "PASS" if error is None and all(checks.values()) else "FAIL"}
        result["cases"].append(case)

    with patch.object(store.student, "today", return_value=date(2026, 11, 30)):
        run("summary", "Summarize the attached document.",
            lambda response, before, after, current: {
                "one_action": len(current.last_plan) == 1 and current.last_plan[0]["tool"] == "document_study",
                "complete": current.last_execution.get("status") == "success",
                "grounded": "unseen-pdfbox-lecture.pdf#page=" in response,
                "no_partial_suffix": "Partial result" not in response and "Remaining action" not in response,
                "no_protected_write": before == after})

        def practice_checks(response, before, after, current):
            numbered = re.findall(r"(?m)^\s*(?:\*\*)?(?:Question\s*)?(\d+)[.) :]", response, re.I)
            return {"one_action": len(current.last_plan) == 1 and current.last_plan[0]["tool"] == "document_study",
                    "requested_count": current.last_plan[0]["arguments"].get("count") == 5 if current.last_plan else False,
                    "five_questions": len(set(numbered)) == 5,
                    "grounded": "unseen-pdfbox-lecture.pdf#page=" in response,
                    "dependency_recovery_bounded": current.last_execution.get("replans", 0) <= 1,
                    "no_protected_write": before == after}

        run("practice_five", "Generate five practice questions from this document.", practice_checks)

        run("objective_proposal",
            "Propose a learning objective and a study task based on this document for December 3, 2026.",
            lambda response, before, after, current: {
                "proposal_tool": len(current.last_plan) == 1 and current.last_plan[0]["tool"] == "document_objective",
                "supported_title": "Apache PDFBox for Java PDF Processing" in response,
                "target_date": "2026-12-03" in response,
                "approval_required": "approval_required" in response and "confirmation" in response,
                "no_protected_write": before == after})

    result["summary"] = {"passed": sum(case["verdict"] == "PASS" for case in result["cases"]),
                         "count": len(result["cases"])}
    result["verdict"] = "PASS" if result["summary"]["passed"] == result["summary"]["count"] else "FAIL"
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    store.db.close()
    temp.cleanup()
    print(json.dumps({"artifact": str(OUTPUT), "verdict": result["verdict"],
                      "summary": result["summary"],
                      "latencies_ms": {case["id"]: case["latency_ms"] for case in result["cases"]}}, indent=2))
    if result["verdict"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
