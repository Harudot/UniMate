"""Explicit commands for learning assessments and task approval."""
from .student import fields


COMMANDS = {
    "path": ("path", {"language"}, set()),
    "placement": ("issue", {"language", "goal_id"}, set()),
    "practice": ("issue", {"topic", "goal_id"}, {"topic"}),
    "quiz": ("quiz", {"quiz_id"}, {"quiz_id"}),
    "submit": ("submit", {"quiz_id", "answers"}, {"quiz_id", "answers"}),
    "feedback": ("feedback", {"quiz_id"}, {"quiz_id"}),
    "progress": ("progress", {"topic"}, {"topic"}),
    "next": ("recommend", {"language", "topic"}, set()),
    "lesson": ("lesson", {"topic"}, {"topic"}),
    "reviews": ("reviews", {"topic"}, set()),
    "accept": ("accept", {"topic", "assessment_id", "scheduled_date", "estimated_minutes"},
               {"topic", "assessment_id", "scheduled_date", "estimated_minutes"}),
    "objective": ("propose_objective", {"title", "language", "target_date", "criteria", "minutes"},
                  {"title", "language", "target_date", "criteria", "minutes"}),
    "objective-accept": ("accept_objective", {"title", "language", "target_date", "criteria", "minutes", "confirmation"},
                         {"title", "language", "target_date", "criteria", "minutes", "confirmation"}),
}


def execute(learning, action, data):
    method, allowed, required = COMMANDS[action]
    fields(data, allowed, required)
    if action.startswith("objective"):
        data["estimated_minutes"] = data.pop("minutes")
    return getattr(learning, method)(**data)
