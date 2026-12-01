"""Deterministic, evidence-based career role and competency analysis."""
import json
import hashlib
import re

from .analytics import Analytics
from .curriculum import TOPICS, prerequisites
from .productivity import time_value
from .runtime import UniMateError


def competency(topic, stage):
    return {"id": topic, "title": TOPICS[topic].title, "stage": stage,
            "prerequisites": tuple(prerequisites(topic))}


ROLE_DEFINITIONS = {
    "python developer": {
        "languages": ("python",),
        "competencies": tuple(competency(topic, stage) for topic, stage in (
            ("python.values", "foundation"), ("python.lists", "foundation"),
            ("python.functions", "programming"), ("python.dictionaries", "intermediate"),
            ("python.iterators", "advanced"), ("python.decorators", "advanced"))),
        "milestones": ("Build a tested command-line Python application.",
                       "Explain design choices and assessment evidence in a project README."),
    },
    "java developer": {
        "languages": ("java",),
        "competencies": tuple(competency(topic, stage) for topic, stage in (
            ("java.types", "foundation"), ("java.classes", "foundation"),
            ("java.inheritance", "programming"), ("java.polymorphism", "intermediate"),
            ("java.generics", "advanced"), ("java.generic_methods", "advanced"))),
        "milestones": ("Build a tested command-line Java application.",
                       "Explain object-oriented and type-safety choices in a project README."),
    },
    "backend developer": {
        "languages": ("python", "java"),
        "competencies": tuple(competency(topic, stage) for topic, stage in (
            ("python.values", "foundation"), ("java.types", "foundation"),
            ("python.functions", "programming"), ("java.classes", "programming"),
            ("python.dictionaries", "intermediate"), ("java.generics", "advanced"))),
        "milestones": ("Build a small service with validated inputs and persistent data.",
                       "Add automated tests and document its API and failure behavior."),
    },
    "software engineer": {
        "languages": ("python", "java"),
        "competencies": tuple(competency(topic, stage) for topic, stage in (
            ("python.values", "foundation"), ("java.types", "foundation"),
            ("python.functions", "programming"), ("java.classes", "programming"),
            ("python.iterators", "intermediate"), ("java.polymorphism", "intermediate"))),
        "milestones": ("Deliver a tested application from written requirements.",
                       "Document architecture, trade-offs, and reproducible verification."),
    },
    "cloud or devops engineer": {
        "languages": ("python",),
        "competencies": tuple(competency(topic, stage) for topic, stage in (
            ("python.values", "foundation"), ("python.lists", "foundation"),
            ("python.functions", "programming"), ("python.dictionaries", "intermediate"))),
        "milestones": ("Automate a repeatable local deployment workflow.",
                       "Add health checks, logs, rollback notes, and verification steps."),
    },
    "systems engineer": {
        "languages": ("java", "python"),
        "competencies": tuple(competency(topic, stage) for topic, stage in (
            ("java.types", "foundation"), ("python.values", "foundation"),
            ("java.classes", "programming"), ("python.iterators", "intermediate"),
            ("java.generics", "advanced"))),
        "milestones": ("Build a diagnostic tool with clear resource and error handling.",
                       "Measure behavior and document operational limits."),
    },
}

ROLE_ALIASES = {
    "python": "python developer", "java": "java developer", "backend": "backend developer",
    "software": "software engineer", "devops": "cloud or devops engineer",
    "cloud": "cloud or devops engineer", "cloud engineer": "cloud or devops engineer",
    "devops engineer": "cloud or devops engineer", "systems": "systems engineer",
}


class Career:
    """Read-only career analysis over curriculum and recorded student evidence."""

    def __init__(self, store, learning):
        self.store, self.db, self.learning = store, store.db, learning
        self.analytics = Analytics(store)
        self._pending_career_objective = None

    @staticmethod
    def normalize_role(role):
        if not isinstance(role, str) or not role.strip() or len(role) > 100:
            raise UniMateError("Enter a career role.")
        key = re.sub(r"\s+", " ", role.strip().lower())
        key = ROLE_ALIASES.get(key, key)
        if key not in ROLE_DEFINITIONS:
            raise UniMateError("Supported career roles: " + ", ".join(x.title() for x in ROLE_DEFINITIONS) + ".")
        return key

    def topic_state(self, topic):
        completed = self.db.execute("""SELECT 1 FROM student_events
            WHERE kind='completed_topic' AND source='skill' AND topic=? LIMIT 1""", (topic,)).fetchone()
        progress = self.learning.progress(topic)
        if completed or progress["mastered"]:
            return "demonstrated", "Recorded skill assessment mastery or completed-topic evidence."
        if progress["attempts_considered"]:
            if progress["weakness"]:
                return "not_yet_demonstrated", "Repeated skill assessments currently show a weakness."
            return "developing", "Skill assessment evidence exists, but mastery is not established."
        return "insufficient_evidence", "No verified skill assessment or completed-topic evidence is recorded."

    def analyze(self, role):
        key = self.normalize_role(role)
        definition = ROLE_DEFINITIONS[key]
        rows = []
        for item in definition["competencies"]:
            state, evidence = self.topic_state(item["id"])
            rows.append({**item, "prerequisites": list(item["prerequisites"]),
                         "state": state, "evidence": evidence})
        counts = {state: sum(row["state"] == state for row in rows) for state in
                  ("demonstrated", "developing", "not_yet_demonstrated", "insufficient_evidence")}
        profile = self.store.student.profile()
        analytics = self.analytics.select("lifetime")
        career_goals = [goal for goal in self.store.student.goals(category="career")]
        return {
            "role": key.title(),
            "mapping_kind": "Curated UniMate competency map; not live employer or hiring-market data.",
            "languages": list(definition["languages"]),
            "profile_evidence": {name: profile[name] for name in
                ("preferred_language", "programming_experience", "career_goals", "available_study_hours")
                if name in profile},
            "competencies": rows,
            "state_counts": counts,
            "milestones": list(definition["milestones"]),
            "recorded_career_goals": [{"id": goal["id"], "title": goal["title"],
                                       "completed": goal["completed_at"] is not None}
                                      for goal in career_goals],
            "analytics_evidence": {"assessment_count": analytics["assessments"]["count"],
                                   "topics_with_assessment": analytics["curriculum"]["topics_with_assessment"]},
            "interpretation": "Missing records are insufficient evidence, not proof that the student lacks a skill.",
        }

    def roadmap(self, role):
        """Build prerequisite-ordered learning suggestions without writing student records."""
        analysis = self.analyze(role)
        profile = analysis["profile_evidence"]
        by_id = {row["id"]: row for row in analysis["competencies"]}
        remaining = set(by_id)
        ordered = []
        while remaining:
            ready = sorted(key for key in remaining
                           if not (set(by_id[key]["prerequisites"]) & remaining))
            if not ready:
                raise UniMateError("Career competency prerequisites contain a cycle.")
            for key in ready:
                ordered.append(by_id[key])
                remaining.remove(key)
        stages = []
        for stage in ("foundation", "programming", "intermediate", "advanced"):
            candidates = [row for row in ordered if row["stage"] == stage and row["state"] != "demonstrated"]
            if not candidates:
                continue
            stages.append({"stage": stage, "recommendations": [{
                "topic": row["id"], "title": row["title"], "status": row["state"],
                "prerequisites": [key for key in row["prerequisites"] if key in by_id and by_id[key]["state"] != "demonstrated"],
                "practice": TOPICS[row["id"]].exercise,
            } for row in candidates]})
        return {
            "recorded_facts": {"role": analysis["role"], "profile": profile,
                "existing_career_goals": analysis["recorded_career_goals"],
                "competency_states": {row["id"]: row["state"] for row in ordered},
                "analytics_evidence": analysis["analytics_evidence"]},
            "recommendations": {"stages": stages, "projects": list(ROLE_DEFINITIONS[self.normalize_role(role)]["milestones"]),
                "milestones": [f"Complete a recorded learning assessment for {row['title']} and review its result."
                               for row in ordered if row["state"] != "demonstrated"]},
            "available_study_hours_per_week": profile.get("available_study_hours"),
            "time_guidance": (f"Fit these stages within the recorded {profile['available_study_hours']} weekly hours; duration is not estimated."
                              if "available_study_hours" in profile else "Weekly study availability is not recorded; no duration is assumed."),
            "technical_scope_note": "Curriculum exercises use UniMate's Python and Java knowledge scope. Other role competencies are general project suggestions, not sourced technical claims.",
            "writes_records": False,
        }

    def propose_objective(self, role, target_date, estimated_minutes, topic=None):
        """Preview one career milestone, learning goal and scheduled practice task."""
        key = self.normalize_role(role)
        roadmap = self.roadmap(key)
        candidates = [item for stage in roadmap["recommendations"]["stages"]
                      for item in stage["recommendations"]]
        if topic is not None:
            candidates = [item for item in candidates if item["topic"] == topic]
            if not candidates:
                raise UniMateError("Choose a competency that still needs recorded evidence for this career role.")
        if not candidates:
            raise UniMateError("All mapped curriculum competencies are demonstrated; choose a project milestone manually.")
        selected = candidates[0]
        language = selected["topic"].split(".", 1)[0]
        learning_title = f"Develop {selected['title']} for {ROLE_DEFINITIONS[key]['languages'][0].title()} career practice"
        criteria = f"Complete a recorded assessment for {selected['topic']} and review the result."
        schedule = self.learning.propose_objective(learning_title, language, target_date,
                                                   criteria, estimated_minutes, remember=False)
        result = {
            "career_milestone": {"title": f"Prepare for {key.title()}", "category": "career",
                                 "target_date": target_date,
                                 "criteria": f"Complete the linked {selected['title']} learning milestone."},
            "learning_goal": {"title": learning_title, "category": "learning",
                              "target_date": target_date, "criteria": criteria,
                              "topic": selected["topic"]},
            "practice_task": {"title": f"Practice: {selected['title']}",
                              "scheduled_date": target_date, "due_date": target_date,
                              "estimated_minutes": estimated_minutes,
                              "suggested_start": schedule["generated_recommendation"]["suggested_start"]},
            "approval_required": True, "confirmation": schedule["confirmation"],
            "schedule_check": schedule["generated_recommendation"]["schedule_check"],
            "writes_records": False,
        }
        self._pending_career_objective = {
            "role": key, "topic": selected["topic"], "target_date": target_date,
            "estimated_minutes": estimated_minutes, "confirmation": schedule["confirmation"],
            "proposal": result,
        }
        return result

    def pending_career_approval(self):
        pending = self._pending_career_objective
        if pending is None:
            return None
        arguments = {key: pending[key] for key in (
            "role", "topic", "target_date", "estimated_minutes", "confirmation")}
        return {"kind": "career", "tool": "approve_career_objective",
                "confirmation": pending["confirmation"], "arguments": arguments}

    def cancel_career_approval(self):
        self._pending_career_objective = None

    def accept_objective(self, role, topic, target_date, estimated_minutes, confirmation):
        """Atomically create the exact approved career milestone, learning goal and task."""
        pending = self._pending_career_objective
        if pending is None:
            raise UniMateError("No pending career objective exists. Request a new proposal before approval.")
        expected = pending["confirmation"]
        if confirmation != expected:
            raise UniMateError(f"To create this career milestone, supply confirmation '{expected}'.")
        role_key = pending["role"]
        topic = pending["topic"]
        target_date = pending["target_date"]
        estimated_minutes = pending["estimated_minutes"]
        proposal = pending["proposal"]
        learning_title = proposal["learning_goal"]["title"]
        criteria = proposal["learning_goal"]["criteria"]
        digest = hashlib.sha256((role_key + topic + criteria).encode()).hexdigest()
        request_key = f"career-objective:{target_date}:{digest}"
        self.db.execute("BEGIN IMMEDIATE")
        try:
            existing = self.db.execute("SELECT id FROM tasks WHERE request_id=?", (request_key,)).fetchone()
            if existing:
                links = list(self.db.execute("SELECT goal_id FROM goal_tasks WHERE task_id=? ORDER BY goal_id",
                                             (existing["id"],)))
                goals = [self.store.student.goal(row["goal_id"]) for row in links]
                task = self.store.productivity.display(self.store.productivity.row(existing["id"]))
                self.db.commit()
                return {"career_goal": next(g for g in goals if g["category"] == "career"),
                        "learning_goal": next(g for g in goals if g["category"] == "learning"),
                        "task": task, "already_created": True}
            start = self.learning._objective_schedule(target_date, estimated_minutes)
            learning = proposal["learning_goal"]
            career = proposal["career_milestone"]
            career_id = self.db.execute("""INSERT INTO goals(title,category,cadence,target_date,criteria)
                VALUES(?,'career','once',?,?)""", (career["title"], target_date, career["criteria"])).lastrowid
            learning_id = self.db.execute("""INSERT INTO goals(title,category,cadence,target_date,criteria,parent_id)
                VALUES(?,'learning','once',?,?,?)""",
                (learning["title"], target_date, learning["criteria"], career_id)).lastrowid
            task = proposal["practice_task"]
            end = self.learning._clock_after(start, estimated_minutes)
            task_id = self.db.execute("""INSERT INTO tasks(title,scheduled_date,due_date,request_id,
                estimated_minutes,start_minute,end_minute) VALUES(?,?,?,?,?,?,?)""",
                (task["title"], target_date, target_date, request_key, estimated_minutes,
                 time_value(start), time_value(end, end=True))).lastrowid
            self.db.execute("INSERT INTO goal_tasks VALUES(?,?)", (career_id, task_id))
            self.db.execute("INSERT INTO goal_tasks VALUES(?,?)", (learning_id, task_id))
            task_row = self.store.productivity.row(task_id)
            self.store.productivity.log(task_row, "created")
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        return {"career_goal": self.store.student.goal(career_id),
                "learning_goal": self.store.student.goal(learning_id),
                "task": self.store.productivity.display(self.store.productivity.row(task_id)),
                "already_created": False}
