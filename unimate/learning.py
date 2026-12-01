"""Adaptive learning evidence, quiz lifecycle, and review proposals."""
import json
import hashlib
import re
import uuid
from datetime import date, timedelta

from .curriculum import LEVELS, TOPICS, prerequisites
from .runtime import UniMateError
from .productivity import time_value
from .student import fields, integer, iso_day, text_value

INTERVALS = (1, 3, 7, 14, 30)
OBJECTIVE_GENERIC_TERMS = {
    "a", "an", "and", "apply", "attached", "based", "basic", "basics", "comprehend",
    "concept", "concepts", "core", "develop", "document", "explore", "fundamental",
    "fundamentals", "implement", "improve", "key", "learn", "learning", "lecture",
    "master", "objective", "of", "overview", "practice", "review", "study", "the",
    "topic", "understand", "using", "with",
}


def topic_key(value):
    key = text_value(value, "topic", 80).lower()
    if key not in TOPICS:
        raise UniMateError("Unknown topic. Use /learn path to find a Python or Java topic ID.")
    return key


def objective_grade(item, answer):
    key = text_value(answer, "answer", 1).upper()
    if key not in item["choices"]:
        raise UniMateError("Use one of the displayed option letters.")
    return {"correct": key == item["key"], "expected": item["choices"][item["key"]]}


def rubric_feedback(item, answer):
    answer = text_value(answer, "open answer", 3000).casefold()
    checks = []
    for label, terms in item["rubric"]:
        found = any(re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", answer) for term in terms)
        checks.append({"criterion": label, "related_terms_found": found})
    return {"checks": checks, "uncertainty": "High. These are text cues. Manually check reasoning and code semantics. "
                                             "This feedback contributes no mastery points."}


def mastery(recent):
    correct = [event for event in recent if event["correct"]]
    percent = round(100 * len(correct) / len(recent), 1) if recent else None
    weak = sum(not event["correct"] for event in recent[:3]) >= 2
    mastered = bool(percent is not None and percent >= 80 and not weak
                    and len({e["date"] for e in correct}) >= 2
                    and len({e["variant"] for e in correct}) >= 2)
    return {"attempts_considered": len(recent), "objective_percent": percent,
            "weakness": weak, "mastered": mastered}


def next_review(today, correct, previous):
    if not correct:
        return 0, today + timedelta(days=1)
    if previous and today < date.fromisoformat(previous["review_due"]):
        return previous["streak"], date.fromisoformat(previous["review_due"])
    streak = min((previous["streak"] if previous else 0) + 1, len(INTERVALS))
    return streak, today + timedelta(days=INTERVALS[streak - 1])


class Learning:
    def __init__(self, store, skills):
        self.store = store
        self.db = store.db
        self.student = store.student
        self.skills = skills
        # Proposal state is deliberately session-local: previewing an objective
        # must not mutate the student database. Approval consumes only this
        # validated canonical data, never model-regenerated arguments.
        self._pending_document_objective = None

    def language(self, language=None):
        if language is None:
            language = self.student.profile().get("preferred_language")
        if language not in ("java", "python"):
            raise UniMateError("Choose language python or java, or set preferred_language in your profile.")
        return language

    def evidence(self, topic):
        rows = self.db.execute("""SELECT id,details FROM student_events
            WHERE topic=? AND kind='assessment' AND source='skill'
              AND json_type(details,'$.quiz_id')='text'
            ORDER BY id DESC LIMIT 5""", (topic,))
        return [{"assessment_id": row["id"], **json.loads(row["details"])} for row in rows]

    def progress(self, topic):
        topic = topic_key(topic)
        recent = self.evidence(topic)
        result = {"topic": topic, "title": TOPICS[topic].title, **mastery(recent)}
        if recent:
            result.update({key: recent[0][key] for key in ("assessment_id", "review_due", "streak")})
        return result

    def path(self, language=None):
        language = self.language(language)
        return {level: [{**self.progress(key), "prerequisites": list(topic.prerequisites)}
                       for key, topic in TOPICS.items()
                       if key.startswith(language + ".") and topic.level == level] for level in LEVELS}

    def recommend(self, language=None, topic=None):
        if topic is None:
            path = self.path(language)
            rows = [row for level in LEVELS for row in path[level]]
            today = self.student.today().isoformat()
            due = [r for r in rows if r.get("review_due", "9999") <= today]
            target = (next((r for r in rows if r["weakness"]), None)
                      or min(due, key=lambda r: r["review_due"], default=None)
                      or next((r for r in rows if not r["mastered"]), None))
            if target is None:
                return {"message": "All topics currently meet the mastery threshold. Check /learn reviews for upcoming reviews."}
            topic = target["topic"]
        else:
            topic = topic_key(topic)
            if language is not None and not topic.startswith(self.language(language) + "."):
                raise UniMateError("Choose a topic in the requested language.")
        missing = [] if self.progress(topic)["mastered"] else [
            key for key in prerequisites(topic) if not self.progress(key)["mastered"]]
        next_topic = missing[0] if missing else topic
        return {"target_topic": topic, "next_topic": next_topic, "prerequisites_to_practice": missing,
                "activity": TOPICS[next_topic].exercise,
                "target_practice": TOPICS[topic].exercise}

    def issue(self, topic=None, language=None, goal_id=None):
        if topic is not None:
            topic = topic_key(topic)
            prefix = topic.split(".")[0]
            if language is not None and prefix != self.language(language):
                raise UniMateError("Choose a topic in the requested language.")
            language = prefix
            selected = [topic]
        else:
            language = self.language(language)
            selected = [key for key in TOPICS if key.startswith(language + ".")]
        quiz_id = uuid.uuid4().hex
        items = []
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if goal_id is not None:
                goal = self.student.goal(goal_id)
                if goal["completed_at"]:
                    raise UniMateError("Choose an active goal.")
            for key in selected:
                previous = self.evidence(key)
                questions = TOPICS[key].questions
                variant = (previous[0]["variant"] + 1) % len(questions) if previous else 0
                prompt, correct, *distractors = questions[variant]
                offset = uuid.uuid4().int % 3
                options = [correct, *distractors]
                options = options[-offset:] + options[:-offset] if offset else options
                items.append({"id": str(len(items) + 1), "topic": key, "type": "objective", "prompt": prompt,
                              "choices": dict(zip("ABC", options)), "key": "ABC"[offset], "variant": variant,
                              "prior": previous[0]["assessment_id"] if previous else None})
            if topic:
                entry = TOPICS[topic]
                items.append({"id": "2", "topic": topic, "type": "open", "prompt": entry.exercise, "rubric": entry.rubric})
            self.db.execute("INSERT INTO learning_quizzes(id,language,goal_id,items) VALUES(?,?,?,?)",
                            (quiz_id, language, goal_id, json.dumps(items)))
        return self.quiz(quiz_id)

    def quiz_row(self, quiz_id):
        quiz_id = text_value(quiz_id, "quiz_id", 32)
        row = self.db.execute("SELECT * FROM learning_quizzes WHERE id=?", (quiz_id,)).fetchone()
        if row is None:
            raise UniMateError("Quiz not found.")
        return row

    def quiz(self, quiz_id):
        row = self.quiz_row(quiz_id)
        if row["result"] is not None:
            return {**json.loads(row["result"]), "goal_id": row["goal_id"]}
        return {"quiz_id": row["id"], "language": row["language"], "goal_id": row["goal_id"],
                "items": [{k: v for k, v in item.items() if k not in {"key", "variant", "rubric", "prior"}}
                          for item in json.loads(row["items"])]}

    def submit(self, quiz_id, answers):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.quiz_row(quiz_id)
            if row["result"] is not None:
                raise UniMateError("This quiz was already graded. Use /learn quiz to read its result.")
            items = json.loads(row["items"])
            is_practice = items[-1]["type"] == "open"
            ids = {item["id"] for item in items}
            fields(answers, ids, ids)
            today = self.student.today()
            results = []
            for item in items:
                topic = item["topic"]
                answer = answers[item["id"]]
                if item["type"] == "open":
                    results.append({"id": item["id"], "topic": topic, "submitted_answer": answer,
                                    **rubric_feedback(item, answer)})
                    continue
                graded = objective_grade(item, answer)
                previous = self.evidence(topic)
                if item["prior"] != (previous[0]["assessment_id"] if previous else None):
                    raise UniMateError("Newer assessment evidence exists. Start a fresh quiz.")
                streak, due = next_review(today, graded["correct"], previous[0] if previous else None)
                details = {"quiz_id": row["id"], "date": today.isoformat(), "correct": graded["correct"],
                           "variant": item["variant"], "percent": 100 if graded["correct"] else 0,
                           "review_due": due.isoformat(), "streak": streak}
                assessment_id = self.student.append_event("assessment", topic, details, "skill", row["goal_id"])
                progress = self.progress(topic)
                if progress["weakness"] and not mastery(previous)["weakness"]:
                    self.student.append_event("weakness", topic, {"date": today.isoformat(),
                                              "assessment_id": assessment_id}, "skill", row["goal_id"])
                if progress["mastered"] and not mastery(previous)["mastered"]:
                    self.student.append_event("completed_topic", topic, {"date": today.isoformat(),
                                              "assessment_id": assessment_id}, "skill", row["goal_id"])
                results.append({"id": item["id"], **graded, "progress": progress})
            result = {"quiz_id": row["id"], "goal_id": row["goal_id"], "results": results,
                      "next": self.recommend(topic=items[0]["topic"]) if is_practice
                      else self.recommend(language=row["language"]),
                      "review_proposals": [self.reviews(r["progress"]["topic"])[0]
                                           for r in results if r.get("progress", {}).get("weakness")]}
            if not is_practice:
                counts = {level: {"correct": 0, "total": 0} for level in LEVELS}
                for entry in results:
                    level = TOPICS[entry["progress"]["topic"]].level
                    counts[level]["total"] += 1
                    counts[level]["correct"] += int(entry["correct"])
                suggested = next((level for level in LEVELS if counts[level]["correct"] < counts[level]["total"]),
                                 LEVELS[-1])
                result["placement"] = {"by_level": counts, "suggested_level": suggested,
                                       "note": "A short diagnostic. Mastery still requires evidence across days."}
            self.db.execute("UPDATE learning_quizzes SET result=? WHERE id=?", (json.dumps(result), row["id"]))
        return result

    def feedback(self, quiz_id):
        row = self.quiz_row(quiz_id)
        if row["result"] is None:
            raise UniMateError("Submit the practice quiz before requesting feedback.")
        item = next((i for i in json.loads(row["items"]) if i["type"] == "open"), None)
        if item is None:
            raise UniMateError("Only topic practice quizzes include open-ended answers.")
        result = next(r for r in json.loads(row["result"])["results"] if r["id"] == item["id"])
        rubric = [label for label, _ in item["rubric"]]
        feedback = self.skills.generate(
            "Evaluate the student's answer against each listed criterion separately. For each, indicate met, partial, "
            "or unclear, explain what in the answer supports your judgment, and suggest a correction if needed. "
            "Check the programming reasoning, especially negations and reversed relationships. When correcting a "
            "relationship, describe the classes in the exercise and avoid claims about unspecified classes. "
            "Do not give a numerical grade or claim that the code was executed. If the answer is unclear, say so.",
            {"exercise": item["prompt"], "rubric": rubric, "answer": result["submitted_answer"]},
            "Review my answer against the rubric.")
        return {"quiz_id": row["id"], "feedback": feedback, "criteria": rubric,
                "uncertainty": "AI feedback based on the answer text. Code was not executed. No effect on mastery."}

    def lesson(self, topic):
        topic = topic_key(topic)
        entry = TOPICS[topic]
        language = topic.split(".")[0]
        recommendation = self.recommend(topic=topic)
        weak = self.progress(topic)["weakness"]
        question = f"{entry.title}. Practice: {entry.exercise}"
        source = "java/inheritance.md" if topic == "java.inheritance" else f"{language}/learning-path.md"
        # Curriculum selects this trusted source deterministically; relevance calibration
        # applies to open-ended search rather than this explicit topic-to-source mapping.
        evidence = self.skills.knowledge.retrieve(question, language, source=source, min_score=None)
        profile = self.student.context().get("profile", {})
        preferences = {key: profile[key] for key in ("programming_experience", "learning_preferences") if key in profile}
        explanation = self.skills.generate(
            "Teach one concept, show a short code example and give a practice hint. Base all technical claims "
            "on the supplied notes only. Use recorded learning preferences to choose a presentation style. "
            "Keep examples at the language level and omit implementation details about memory layout. "
            "If the notes do not cover the question, say so. Do not claim any progress was earned.",
            evidence, question + (" Use a simpler example and focus on common mistakes." if weak else ""),
            student_context={"profile": preferences} if preferences else None)
        # The model repeatedly extrapolated storage rules from primitive/reference types.
        if topic == "java.types" and re.search(r"\b(?:memory|stack|heap|address|allocat\w*|storage)\b", explanation, re.I):
            explanation = (
                "In Java, the declared type determines which values a variable can hold and how it can be used. "
                "Use int for whole numbers and String for text. String literals use double quotes.\n\n"
                '```java\nint count = 3;\nString name = "Java";\n```\n\n'
                "Practice hint: change the values while keeping their types."
            )
        with self.db:
            self.student.append_event("learning_history", topic, {"tool": "learning_lesson"}, "skill")
        return {"topic": topic, "lesson": explanation, "exercise": entry.exercise,
                "recommendation": recommendation, "sources": [p["source"] for p in evidence]}

    def reviews(self, topic=None):
        keys = [topic_key(topic)] if topic is not None else TOPICS
        tomorrow = (self.student.today() + timedelta(days=1)).isoformat()
        duration = self.student.profile().get("session_minutes", 25)
        proposals = []
        for key in keys:
            events = self.evidence(key)
            if not events:
                continue
            last = events[0]
            activity = self.recommend(topic=key)
            scheduled_date = max(tomorrow, last["review_due"])
            proposal = {"topic": key, "assessment_id": last["assessment_id"], "review_due": last["review_due"],
                        "scheduled_date": scheduled_date, "title": f"Review {TOPICS[key].title}",
                        "estimated_minutes": duration, "activity": activity["target_practice"],
                        "prerequisite_activity": activity["activity"] if activity["next_topic"] != key else None}
            existing = self.review_task(key, scheduled_date)
            if existing:
                proposal["existing_task"] = {**self.store.public(existing),
                                             "estimated_minutes": existing["estimated_minutes"]}
            proposals.append(proposal)
        return sorted(proposals, key=lambda p: (p["review_due"], p["topic"]))

    @staticmethod
    def grounded_objective_title(candidate, attachment):
        """Keep a supported candidate or derive a reviewable title from document text."""
        evidence_terms = set(re.findall(r"[a-z0-9]+", attachment.text.casefold()))

        def meaningful(value):
            return {term for term in re.findall(r"[a-z0-9]+", value.casefold())
                    if term not in OBJECTIVE_GENERIC_TERMS}

        candidate_terms = meaningful(candidate)
        if candidate_terms and candidate_terms <= evidence_terms:
            return candidate, None
        for raw_line in attachment.text.splitlines():
            line = re.sub(r"^\s*(?:#+|[-*])\s*", "", raw_line).strip()
            if not line or re.fullmatch(r"\[Page \d+\]", line, re.I):
                continue
            words = re.findall(r"[A-Za-z0-9][A-Za-z0-9+.#_-]*", line)
            if meaningful(" ".join(words)):
                grounded = " ".join(words[:10])[:200].strip()
                return grounded, candidate
        raise UniMateError("The attached document does not contain enough text for a supported objective title.")

    def _objective_schedule(self, target_date, minutes):
        """Return the currently valid conflict-free start for an objective."""
        profile = self.student.profile()
        weekdays = profile.get("weekly_availability", [])
        if weekdays:
            available_days = {block["weekday"] for block in weekdays}
            if date.fromisoformat(target_date).strftime("%A").lower() not in available_days:
                raise UniMateError("The proposed date is outside weekly study availability.")
        from .scheduler import windows, gaps
        available, fixed = windows(profile, target_date)
        occupied = list(fixed)
        for task in self.store.productivity.tasks():
            if task["scheduled_date"] == target_date and task["status"] != "cancelled" and task["start_minute"] is not None:
                occupied.append((task["start_minute"], task["end_minute"] + task["break_after"]))
        break_minutes = profile.get("break_minutes", 0)
        slot = next(((start, end) for start, end in gaps(available, occupied)
                     if start + minutes + break_minutes <= end), None)
        if slot is None:
            raise UniMateError("No available conflict-free session fits this objective on the proposed date.")
        return f"{slot[0] // 60:02d}:{slot[0] % 60:02d}"

    def pending_document_approval(self):
        pending = self._pending_document_objective
        if pending is None:
            return None
        return {"kind": "document", "tool": "approve_document_objective",
                "confirmation": pending["confirmation"], "arguments": dict(pending)}

    def cancel_document_approval(self):
        self._pending_document_objective = None

    def propose_objective(self, title, language, target_date, criteria, estimated_minutes, attachment=None,
                          remember=True):
        minutes = integer(estimated_minutes, "estimated_minutes", 1, 1440)
        title = text_value(title, "title", 200)
        criteria = text_value(criteria, "criteria", 1000)
        if language not in ("python", "java"):
            raise UniMateError("Choose Python or Java.")
        target_date = iso_day(target_date)
        today = self.student.today().isoformat()
        if target_date < today:
            raise UniMateError("Study objective target date cannot be in the past.")
        if attachment is not None and attachment.kind != "document":
            raise UniMateError("Attach a PDF, TXT or Markdown lecture.")
        replaced_title = None
        if attachment is not None:
            title, replaced_title = self.grounded_objective_title(title, attachment)
        suggested_start = self._objective_schedule(target_date, minutes)
        confirmation = f"CREATE {title} ON {target_date}"
        if remember:
            self._pending_document_objective = {
                "title": title, "language": language, "target_date": target_date,
                "criteria": criteria, "estimated_minutes": minutes,
                "confirmation": confirmation,
            }
        fact = {"title": title, "target_date": target_date, "criteria": criteria,
                "title_grounding": f"Derived from attached document {attachment.name}." if attachment else "Student supplied."}
        if replaced_title is not None:
            fact["replaced_unsupported_candidate_title"] = replaced_title
        return {"document_fact": fact,
                "generated_recommendation": {"language": language, "estimated_minutes": minutes,
                                             "schedule_check": "Conflict-free available session found.",
                                             "suggested_start": suggested_start},
                "approval_required": True, "confirmation": confirmation}

    def accept_objective(self, title, language, target_date, criteria, estimated_minutes, confirmation):
        pending = self._pending_document_objective
        if pending is None:
            raise UniMateError("No pending document objective exists. Request a new proposal before approval.")
        expected = pending["confirmation"]
        if confirmation != expected:
            raise UniMateError(f"To create this objective, supply confirmation '{expected}'.")
        # Tool arguments are model output and may contain the pre-grounding title.
        # The exact user confirmation authorizes only the stored validated proposal.
        title = pending["title"]
        language = pending["language"]
        target_date = pending["target_date"]
        criteria = pending["criteria"]
        minutes = pending["estimated_minutes"]
        self.db.execute("BEGIN IMMEDIATE")
        try:
            key = f"document-objective:{language}:{target_date}:{hashlib.sha256((title + criteria).encode()).hexdigest()}"
            existing = self.db.execute("SELECT id FROM tasks WHERE request_id=?", (key,)).fetchone()
            if existing:
                task = self.store.productivity.display(self.store.productivity.row(existing["id"]))
                linked = self.db.execute("SELECT goal_id FROM goal_tasks WHERE task_id=?", (existing["id"],)).fetchone()
                goal = self.student.goal(linked["goal_id"])
                self.db.commit()
                return {"goal": goal, "task": task, "already_created": True}
            start = self._objective_schedule(target_date, minutes)
            cursor = self.db.execute("""INSERT INTO goals(title,category,cadence,target_date,criteria)
                VALUES(?,'learning','once',?,?)""", (title, target_date, criteria))
            goal_id = cursor.lastrowid
            end = self._clock_after(start, minutes)
            task_id = self.db.execute("""INSERT INTO tasks(title,scheduled_date,due_date,request_id,
                estimated_minutes,start_minute,end_minute) VALUES(?,?,?,?,?,?,?)""",
                (f"Study objective: {title}", target_date, target_date, key, minutes,
                 time_value(start), time_value(end, end=True))).lastrowid
            self.db.execute("INSERT INTO goal_tasks VALUES(?,?)", (goal_id, task_id))
            task_row = self.store.productivity.row(task_id)
            self.store.productivity.log(task_row, "created")
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        return {"goal": self.student.goal(goal_id),
                "task": self.store.productivity.display(self.store.productivity.row(task_id))}

    @staticmethod
    def _clock_after(start, minutes):
        hour, minute = map(int, start.split(":"))
        value = hour * 60 + minute + minutes
        return f"{value // 60:02d}:{value % 60:02d}"

    @staticmethod
    def review_key(topic, scheduled_date):
        return f"learning-review:{topic}:{scheduled_date}"

    def review_task(self, topic, scheduled_date):
        # Reuse a matching proposal, or surface an outstanding task from an earlier proposal.
        prefix = self.review_key(topic, "")
        exact = self.review_key(topic, scheduled_date)
        return self.db.execute("""SELECT * FROM tasks
            WHERE request_id=? OR (status='pending' AND request_id>=? AND request_id<?)
            ORDER BY (request_id=?) DESC, id LIMIT 1""", (exact, prefix, prefix + "~", exact)).fetchone()

    def accept(self, topic, assessment_id, scheduled_date, estimated_minutes):
        topic = topic_key(topic)
        integer(assessment_id, "assessment_id")
        iso_day(scheduled_date)
        integer(estimated_minutes, "estimated_minutes", 1, 1440)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            proposals = self.reviews(topic)
            if not proposals or any(proposals[0][key] != value for key, value in
                                    (("assessment_id", assessment_id), ("scheduled_date", scheduled_date),
                                     ("estimated_minutes", estimated_minutes))):
                raise UniMateError("Review proposal changed. Run /learn reviews again.")
            proposal = proposals[0]
            event = self.db.execute("SELECT goal_id FROM student_events WHERE id=?", (assessment_id,)).fetchone()
            goal_id = event["goal_id"]
            existing = proposal.get("existing_task")
            if existing:
                if any(existing[key] != proposal[key] for key in ("title", "scheduled_date", "estimated_minutes")) or existing["status"] != "pending":
                    raise UniMateError(f"Review task #{existing['id']} already exists and has changed. Check /tasks show.")
                if goal_id is not None:
                    self.db.execute("INSERT OR IGNORE INTO goal_tasks VALUES(?,?)", (goal_id, existing["id"]))
                return self.store.public(existing)
            return self.store.insert_task(proposal["title"], scheduled_date, None,
                                          self.review_key(topic, scheduled_date), origin="learning_review",
                                          estimated_minutes=estimated_minutes, goal_id=goal_id)
