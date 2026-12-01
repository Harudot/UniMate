"""End-to-end checks against real Ollama. Run as python -m tests.live_demo."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from unimate.agent import Agent
from unimate.attachments import load_file
from unimate.knowledge import Knowledge
from unimate.runtime import Ollama, Settings
from unimate.skills import Skills
from unimate.store import Store


def run():
    runtime = Ollama(Settings.load())
    assert {runtime.settings.model, runtime.settings.embedding} <= runtime.models()
    print("PASS actual model availability", flush=True)
    with tempfile.TemporaryDirectory() as temp:
        store = Store(Path(temp))
        try:
            knowledge = Knowledge(store, runtime)
            print("INGEST", knowledge.ingest(), flush=True)
            for lang, q, expected in [
                ("python", "How can I append an item to a list?", "python/lists.md"),
                ("java", "Which field gives the length of a Java array?", "java/arrays.md"),
                ("python", "How do I look up a missing dictionary key?", "python/dictionaries.md"),
                ("java", "How do I catch NumberFormatException?", "java/exceptions.md"),
            ]:
                source = knowledge.retrieve(q, lang)[0]["source"]
                assert source.startswith(expected + "#"), (q, source)
                print("PASS top-1", source, flush=True)
            agent = Agent(Skills(store, knowledge, runtime))
            cases = [
                ("Add a task titled Review Java arrays for 2026-12-01.", None, ["Review Java arrays", "2026-12-01"]),
                ("Move task #1 to 2026-12-02.", None, ["2026-12-02"]),
                ("Mark task #1 complete.", None, ["completed"]),
                ("List my tasks for 2026-12-02.", None, ["Review Java arrays", "completed"]),
                ("Which field gives the length of an array in Java?", None, ["length", "java/arrays.md"]),
                ("Teach me how to add an item to a Python list. Give me an exercise.", None, ["append", "exercise", "python/lists.md"]),
                ("Make a one-week Python career skill plan for a junior developer with 30 minutes a day.", None, ["python", "30", "Sources consulted"]),
                ("Summarize the attached study notes.", "notes.md", ["20", "array", "notes.md#"]),
                ("Analyze the minutes column of my attached CSV.", "study.csv", ["30", "minutes"]),
                ("Teach me how to write a C++ template.", None, ["java", "python"]),
            ]
            for question, filename, keywords in cases:
                if filename:
                    agent.attachment = load_file(Path(__file__).resolve().parents[1] / "examples" / filename)
                answer = agent.ask(question)
                print("RESULT", question, answer[:350], flush=True)
                assert all(k.lower() in answer.lower() for k in keywords), (question, answer)
                assert "Partial result:" not in answer and "Remaining action could not finish:" not in answer, answer
                if filename == "study.csv":
                    assert json.loads(answer)["columns"]["minutes"]["mean"] == 30
                if "C++" in question:
                    assert "Sources consulted" not in answer, answer
                print("PASS", question, flush=True)
            # Cross the normal CLI process boundary using the same persisted database.
            result = subprocess.run(
                [sys.executable, "-m", "unimate", "ask", "List only my unfinished tasks."],
                cwd=Path(__file__).resolve().parents[1],
                env={**os.environ, "UNIMATE_DATA": temp, "PYTHONUTF8": "1"},
                capture_output=True, encoding="utf-8", timeout=300,
            )
            assert result.returncode == 0 and "No matching tasks." in result.stdout, (result.stdout, result.stderr)
            print("PASS CLI reopened the database and filtered unfinished tasks", flush=True)
        finally:
            store.db.close()


if __name__ == "__main__":
    run()
