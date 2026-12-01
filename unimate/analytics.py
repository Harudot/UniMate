"""Deterministic, evidence-only analytics over a single student's SQLite records."""
import json
from datetime import date, datetime, timedelta

from .curriculum import TOPICS, prerequisites
from .runtime import UniMateError

ACTIVITY_KINDS = {"assessment", "study_session", "completed_topic"}


def parse_day(value, name):
    try:
        if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
            raise ValueError
        return date.fromisoformat(value)
    except ValueError as exc:
        raise UniMateError(f"{name} must use YYYY-MM-DD.") from exc


class Analytics:
    def __init__(self, store):
        self.store, self.db = store, store.db

    def report(self, start=None, end=None):
        today = self.store.student.today()
        end_day = parse_day(end, "end") if end is not None else today
        start_day = parse_day(start, "start") if start is not None else end_day - timedelta(days=6)
        if start_day > end_day:
            raise UniMateError("start date must not follow end date")
        start_text, end_text = start_day.isoformat(), end_day.isoformat()

        tasks = self.db.execute("SELECT status,due_date FROM tasks").fetchall()
        completed = sum(row["status"] == "completed" for row in tasks)
        pending = sum(row["status"] == "pending" for row in tasks)
        overdue = sum(row["status"] == "pending" and row["due_date"] is not None
                      and row["due_date"] < today.isoformat() for row in tasks)
        goals = self.db.execute("SELECT completed_at FROM goals").fetchall()
        goals_completed = sum(row["completed_at"] is not None for row in goals)

        rows = self.db.execute("""SELECT topic,details,recorded_at,source
            FROM student_events WHERE kind='assessment'""").fetchall()
        per_topic = {}
        assessment_values = {"python": [], "java": []}
        period_scores = []
        for row in rows:
            try:
                result = json.loads(row["details"])
                if not isinstance(result, dict):
                    continue
                if "earned" in result and "possible" in result:
                    if type(result["earned"]) not in (int, float) or type(result["possible"]) not in (int, float):
                        continue
                    earned, possible = float(result["earned"]), float(result["possible"])
                    if earned < 0 or possible <= 0 or earned > possible:
                        continue
                    percent = 100 * earned / possible
                elif (row["source"] == "skill" and isinstance(result.get("quiz_id"), str)
                      and type(result.get("percent")) in (int, float)
                      and 0 <= result["percent"] <= 100):
                    # Adaptive Learning stores deterministic objective grading as
                    # a verified percentage rather than earned/possible points.
                    percent = float(result["percent"])
                else:
                    continue
            except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                continue
            per_topic.setdefault(row["topic"], []).append(percent)
            if row["recorded_at"] and start_text <= row["recorded_at"][:10] <= end_text:
                period_scores.append(percent)
            language = row["topic"].partition(".")[0]
            if language in assessment_values:
                assessment_values[language].append(percent)

        activity_rows = self.db.execute("""SELECT kind,recorded_at FROM student_events
            WHERE kind IN ('assessment','study_session','completed_topic')
              AND date(recorded_at) BETWEEN ? AND ? ORDER BY recorded_at,id""",
            (start_text, end_text)).fetchall()
        by_day = {(start_day + timedelta(days=i)).isoformat(): 0
                  for i in range((end_day-start_day).days + 1)}
        active_days = set()
        for row in activity_rows:
            try:
                day = datetime.fromisoformat(row["recorded_at"].replace("Z", "+00:00")).date().isoformat()
            except (TypeError, ValueError):
                continue
            if day in by_day:
                by_day[day] += 1
                active_days.add(day)
        streak_rows = self.db.execute("""SELECT recorded_at FROM student_events
            WHERE kind IN ('assessment','study_session','completed_topic') AND date(recorded_at)<=?
            ORDER BY recorded_at""", (end_text,)).fetchall()
        streak_days = set()
        for row in streak_rows:
            try:
                streak_days.add(datetime.fromisoformat(row["recorded_at"].replace("Z", "+00:00")).date())
            except (AttributeError, ValueError):
                continue
        streak = 0
        cursor = end_day
        while cursor in streak_days:
            streak += 1
            cursor -= timedelta(days=1)

        topic_results = []
        for topic, values in sorted(per_topic.items()):
            avg = round(sum(values) / len(values), 2)
            topic_results.append({"topic": topic, "attempts": len(values), "average_percent": avg,
                                  "signal": "strong" if len(values) >= 2 and avg >= 80 else
                                            "weak" if len(values) >= 2 and avg < 60 else "limited_evidence"})
        curriculum_topics = len(TOPICS)
        period_task_completions = self.db.execute("""SELECT COUNT(*) FROM student_events
            WHERE kind='task_history' AND json_extract(details,'$.action')='completed'
              AND date(recorded_at) BETWEEN ? AND ?""", (start_text,end_text)).fetchone()[0]
        period_goal_completions = self.db.execute("""SELECT COUNT(*) FROM goals
            WHERE completed_at IS NOT NULL AND date(completed_at) BETWEEN ? AND ?""",
            (start_text,end_text)).fetchone()[0]
        return {
            "period": {"start": start_text, "end": end_text},
            "tasks": {"total": len(tasks), "completed": completed, "pending": pending,
                      "overdue_pending": overdue, "completion_rate": round(completed/len(tasks), 4) if tasks else None},
            "goals": {"total": len(goals), "completed": goals_completed, "open": len(goals)-goals_completed,
                      "completion_rate": round(goals_completed/len(goals), 4) if goals else None},
            "assessments": {"count": sum(map(len, per_topic.values())),
                            "average_percent": round(sum(v for values in per_topic.values() for v in values)
                                                     / sum(map(len, per_topic.values())), 2) if per_topic else None,
                            "by_language": {lang: {"count": len(values),
                                "average_percent": round(sum(values)/len(values), 2) if values else None}
                                for lang, values in assessment_values.items()}, "by_topic": topic_results},
            "curriculum": {"topics_with_assessment": len(per_topic), "topics_in_curriculum": curriculum_topics,
                           "coverage": round(len(set(per_topic) & set(TOPICS))/curriculum_topics, 4) if curriculum_topics else None},
            "activity": {"events_by_day": by_day, "active_days": len(active_days),
                         "study_streak_days_ending_today": streak},
            "period_metrics": {"completed_tasks": period_task_completions,
                               "completed_goals": period_goal_completions,
                               "assessment_count": len(period_scores),
                               "assessment_average_percent": round(sum(period_scores)/len(period_scores),2) if period_scores else None},
            "definitions": {
                "task_completion_rate": "completed / all stored tasks; cancelled tasks remain in denominator; null when no tasks",
                "goal_completion_rate": "completed / all stored goals; null when no goals",
                "assessment_average": "arithmetic mean of valid earned/possible percentages; null when no valid assessment",
                "activity": "count of assessment, study_session and completed_topic events by recorded_at date; learning_history lessons excluded",
                "streak": "consecutive dates ending today with at least one qualifying activity event; zero if today has none",
                "topic_signal": "strong requires at least 2 valid assessments and average >=80%; weak requires at least 2 and average <60%; otherwise limited_evidence",
                "goal_progress": "completed goals / all goals; criteria are not automatically graded",
                "historical_limits": "Study duration is not summed because event details do not have a reliable duration field across all sources; invalid or absent timestamps are excluded from activity; topic mastery is not inferred here."
            }
        }

    def weekly(self, end=None):
        end_day = parse_day(end, "end") if end else self.store.student.today()
        return self.report((end_day-timedelta(days=6)).isoformat(), end_day.isoformat())

    def monthly(self, year, month):
        if type(year) is not int or type(month) is not int:
            raise UniMateError("year and month must be integers.")
        try:
            first = date(year, month, 1)
        except ValueError as exc:
            raise UniMateError("Invalid month.") from exc
        last = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
        return self.report(first.isoformat(), last.isoformat())

    def select(self, period="weekly", start=None, end=None, year=None, month=None):
        if period == "weekly":
            return self.weekly(end)
        if period == "monthly":
            anchor = self.store.student.today()
            return self.monthly(year if year is not None else anchor.year,
                                month if month is not None else anchor.month)
        if period == "custom":
            if start is None or end is None:
                raise UniMateError("Custom analytics require start and end dates.")
            return self.report(start, end)
        if period == "lifetime":
            today = self.store.student.today().isoformat()
            first = self.db.execute("""SELECT MIN(date(recorded_at)) FROM student_events
                WHERE date(recorded_at) IS NOT NULL AND date(recorded_at)<=?""", (today,)).fetchone()[0]
            return self.report(first or today, today)
        raise UniMateError("Choose weekly, monthly, custom or lifetime analytics.")

    @staticmethod
    def recommendations(report, language=None):
        lines = []
        if report["tasks"]["overdue_pending"]:
            lines.append(f"Prioritize {report['tasks']['overdue_pending']} overdue pending task(s).")
        topics = [row for row in report["assessments"]["by_topic"]
                  if language is None or row["topic"].startswith(language + ".")]
        weak = [row for row in topics if row["signal"] == "weak"]
        if weak:
            target = weak[0]["topic"]
            known_strong = {row["topic"] for row in topics if row["signal"] == "strong"}
            missing = [TOPICS[key].title for key in prerequisites(target) if key not in known_strong]
            suffix = f" First practice: {', '.join(missing)}." if missing else ""
            lines.append(f"Review {TOPICS[target].title} ({weak[0]['average_percent']:.2f}% across {weak[0]['attempts']} assessments).{suffix}")
        elif not topics:
            scope = language.title() if language else "Python or Java"
            lines.append(f"Take a {scope} assessment before drawing learning-strength conclusions.")
        elif any(row["signal"] == "limited_evidence" for row in topics):
            lines.append("Collect at least two assessments for limited-evidence topics before inferring strength or weakness.")
        if report["goals"]["open"]:
            lines.append(f"Review the next action for {report['goals']['open']} open goal(s).")
        return lines or ["Continue the current study plan and collect assessment evidence."]

    @staticmethod
    def format(report, period, language=None, focus="overview"):
        def percent(value):
            return "insufficient data" if value is None else f"{value*100:.1f}%"
        def score(value):
            return "insufficient data" if value is None else f"{value:.2f}%"
        p, tasks, goals, assessments = report["period"], report["tasks"], report["goals"], report["assessments"]
        lines = [f"Student analytics — {period} period {p['start']} to {p['end']}"]
        if focus in ("overview","tasks","recommendations"):
            lines.append(f"Lifetime tasks: {tasks['completed']}/{tasks['total']} completed ({percent(tasks['completion_rate'])}); {tasks['pending']} pending; {tasks['overdue_pending']} overdue.")
            lines.append(f"Period task completions: {report['period_metrics']['completed_tasks']}.")
        if focus in ("overview","learning","recommendations"):
            selected = assessments["by_language"].get(language) if language else None
            label = language.title() if language else "All-language"
            count = selected["count"] if selected else assessments["count"]
            average = selected["average_percent"] if selected else assessments["average_percent"]
            lines.append(f"Lifetime {label} assessments: {count}; average: {score(average)}.")
            lines.append(f"Period assessments: {report['period_metrics']['assessment_count']}; average: {score(report['period_metrics']['assessment_average_percent'])}.")
            lines.append(f"Period learning activity: {report['activity']['active_days']} active day(s); streak ending {p['end']}: {report['activity']['study_streak_days_ending_today']} day(s).")
            topic_rows=[x for x in assessments["by_topic"] if language is None or x["topic"].startswith(language+".")]
            weak=[x["topic"] for x in topic_rows if x["signal"]=="weak"]
            strong=[x["topic"] for x in topic_rows if x["signal"]=="strong"]
            lines.append("Measured strong topics: " + (", ".join(strong) if strong else "none; insufficient evidence where fewer than two assessments exist") + ".")
            lines.append("Measured weak topics: " + (", ".join(weak) if weak else "none") + ".")
        if focus in ("overview","goals","recommendations"):
            lines.append(f"Lifetime goals: {goals['completed']}/{goals['total']} completed ({percent(goals['completion_rate'])}); {goals['open']} open. Period completions: {report['period_metrics']['completed_goals']}.")
        if focus in ("overview","recommendations"):
            lines.append("Recommendations (derived from recorded evidence):")
            lines.extend("- " + item for item in Analytics.recommendations(report, language))
        return "\n".join(lines)
