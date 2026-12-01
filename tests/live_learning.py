"""Phase 4 acceptance using real Ollama and separate CLI processes."""
import json
import os
import subprocess
import sys
import tempfile


def run():
    with tempfile.TemporaryDirectory() as directory:
        env = {**os.environ, "UNIMATE_DATA": directory, "PYTHONUTF8": "1"}

        def cli(*args, data=None):
            process = subprocess.run(
                [sys.executable, "-B", "-m", "unimate", *args],
                input=json.dumps(data) if data is not None else "",
                encoding="utf-8", capture_output=True, env=env, timeout=300,
            )
            assert process.returncode == 0, (args, process.stderr, process.stdout)
            return process.stdout if args[0] == "ask" else json.loads(process.stdout)

        index = cli("ingest")
        assert index["documents"] >= 9, index
        print("PASS live curriculum ingestion", index, flush=True)
        cli("profile", "set", data={"preferred_language": "java", "session_minutes": 35})
        topic = "java.inheritance"
        practice = {"topic": topic}
        written_answer = "Dog extends Animal. Dog is the superclass. Dog overrides speak."

        def answer(expected, correct):
            quiz = cli("learn", "practice", data=practice)
            choices = quiz["items"][0]["choices"]
            assert expected in choices.values(), choices
            letter = next(key for key, value in choices.items() if (value == expected) == correct)
            return cli("learn", "submit", data={"quiz_id": quiz["quiz_id"],
                                               "answers": {"1": letter, "2": written_answer}})

        answer("class Dog extends Animal", False)
        weak = answer("Animal", False)
        assert weak["results"][0]["progress"]["weakness"], weak
        assert weak["next"]["prerequisites_to_practice"] == ["java.types", "java.classes"], weak
        assert not cli("tasks", "list")
        print("PASS live weakness and prerequisites", flush=True)

        next_topic = json.loads(cli("ask", "What curriculum topic should I study next based on my Java assessment weakness?"))
        assert next_topic["next_topic"] == "java.types", next_topic
        lesson = cli("learn", "lesson", data=practice)
        assert lesson["sources"] and all(s.startswith("java/inheritance.md#") for s in lesson["sources"]), lesson
        assert "extends" in lesson["lesson"].lower() and lesson["exercise"], lesson
        print("PASS live agent recommendation, retrieval and lesson", flush=True)

        feedback = cli("learn", "feedback", data={"quiz_id": weak["quiz_id"]})
        prose = feedback["feedback"].lower()
        assert all(word in prose for word in ("animal", "dog", "superclass")), feedback
        assert "No effect on mastery" in feedback["uncertainty"], feedback
        print("PASS live rubric feedback", feedback["feedback"], flush=True)

        graded = answer("super()", True)
        assert graded["results"][0]["progress"]["objective_percent"] == 33.3, graded
        preview = cli("learn", "reviews", data=practice)[0]
        assert not cli("tasks", "list")
        approval = {key: preview[key] for key in ("topic", "assessment_id", "scheduled_date", "estimated_minutes")}
        task = cli("learn", "accept", data=approval)
        assert cli("tasks", "show", data={"id": task["id"]})["estimated_minutes"] == 35
        assert cli("learn", "accept", data=approval) == task
        assert cli("learn", "progress", data=practice)["attempts_considered"] == 3
        print("PASS live reassessment, approved review, idempotency and restart", task, flush=True)


if __name__ == "__main__":
    run()
