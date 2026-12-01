"""Atomic, additive migration from the original unversioned SQLite store."""
from .runtime import UniMateError

VERSION = 4
LEGACY = {
    "tasks": {"id", "title", "scheduled_date", "due_date", "status", "request_id"},
    "documents": {"source", "language", "digest", "model"},
    "chunks": {"source", "ordinal", "body", "vector"},
}

BASE = (
    """CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY, title TEXT NOT NULL, scheduled_date TEXT NOT NULL,
        due_date TEXT, status TEXT NOT NULL DEFAULT 'pending', request_id TEXT UNIQUE)""",
    "CREATE INDEX IF NOT EXISTS tasks_by_date ON tasks(scheduled_date)",
    """CREATE TABLE IF NOT EXISTS documents (
        source TEXT PRIMARY KEY, language TEXT NOT NULL, digest TEXT NOT NULL, model TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS chunks (
        source TEXT NOT NULL REFERENCES documents(source) ON DELETE CASCADE,
        ordinal INTEGER NOT NULL, body TEXT NOT NULL, vector BLOB NOT NULL,
        PRIMARY KEY(source, ordinal))""",
)

UPGRADE = (
    """CREATE TABLE student_profile (
        id INTEGER PRIMARY KEY CHECK(id=1),
        settings TEXT NOT NULL CHECK(json_valid(settings) AND json_type(settings)='object'))""",
    """CREATE TABLE goals (
        id INTEGER PRIMARY KEY, title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 200),
        category TEXT NOT NULL CHECK(category IN ('academic','learning','career')),
        cadence TEXT NOT NULL CHECK(cadence IN ('daily','weekly','once')),
        target_date TEXT NOT NULL CHECK(length(target_date)=10 AND date(target_date,'+0 days') IS target_date),
        criteria TEXT NOT NULL CHECK(length(trim(criteria))>0),
        parent_id INTEGER REFERENCES goals(id) ON DELETE RESTRICT,
        evidence TEXT, completed_at TEXT,
        CHECK((completed_at IS NULL) = (evidence IS NULL)), CHECK(parent_id IS NULL OR parent_id<>id))""",
    """CREATE TABLE goal_tasks (
        goal_id INTEGER NOT NULL REFERENCES goals(id) ON DELETE CASCADE,
        task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
        PRIMARY KEY(goal_id,task_id))""",
    """CREATE TABLE student_events (
        id INTEGER PRIMARY KEY, recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        kind TEXT NOT NULL CHECK(kind IN ('learning_history','completed_topic','assessment','weakness',
            'study_session','task_history','career_milestone','goal_completed')),
        source TEXT NOT NULL CHECK(source IN ('student','skill','task','goal')),
        topic TEXT NOT NULL CHECK(length(trim(topic)) BETWEEN 1 AND 500),
        details TEXT NOT NULL CHECK(json_valid(details) AND json_type(details)='object'),
        goal_id INTEGER REFERENCES goals(id) ON DELETE SET NULL,
        task_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL)""",
    "CREATE INDEX events_by_kind ON student_events(kind,id DESC)",
)

# Validate future changes without rewriting or silently repairing any V1 rows.
TASK_GUARD = """
    WHEN length(trim(NEW.title)) NOT BETWEEN 1 AND 200
      OR NEW.status NOT IN ('pending','completed','cancelled')
      OR date(NEW.scheduled_date,'+0 days') IS NOT NEW.scheduled_date
      OR (NEW.due_date IS NOT NULL AND date(NEW.due_date,'+0 days') IS NOT NEW.due_date)
    BEGIN SELECT RAISE(ABORT,'Invalid task fields'); END
"""


SCHEDULING = (
    "ALTER TABLE tasks ADD COLUMN priority TEXT NOT NULL DEFAULT 'normal' CHECK(priority IN ('low','normal','high','urgent'))",
    "ALTER TABLE tasks ADD COLUMN estimated_minutes INTEGER CHECK(estimated_minutes BETWEEN 1 AND 1440)",
    "ALTER TABLE tasks ADD COLUMN actual_minutes INTEGER CHECK(actual_minutes BETWEEN 0 AND 1440)",
    "ALTER TABLE tasks ADD COLUMN start_minute INTEGER CHECK(start_minute BETWEEN 0 AND 1439)",
    """ALTER TABLE tasks ADD COLUMN end_minute INTEGER CHECK(
        (start_minute IS NULL AND end_minute IS NULL) OR
        (start_minute IS NOT NULL AND end_minute IS NOT NULL AND end_minute BETWEEN start_minute+1 AND 1440))""",
    "ALTER TABLE tasks ADD COLUMN break_after INTEGER NOT NULL DEFAULT 0 CHECK(break_after BETWEEN 0 AND 1440)",
    "ALTER TABLE tasks ADD COLUMN recurrence TEXT CHECK(recurrence IN ('daily','weekly'))",
    "ALTER TABLE tasks ADD COLUMN series_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL",
    "ALTER TABLE tasks ADD COLUMN occurrence_date TEXT",
    "CREATE UNIQUE INDEX task_occurrences ON tasks(series_id,occurrence_date)",
    """CREATE TABLE deleted_occurrences (
        series_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
        occurrence_date TEXT NOT NULL, PRIMARY KEY(series_id,occurrence_date))""",
    """CREATE TABLE task_dependencies (
        task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
        prerequisite_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE RESTRICT,
        PRIMARY KEY(task_id,prerequisite_id), CHECK(task_id<>prerequisite_id))""",
    """CREATE TABLE schedule_proposals (
        id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, payload TEXT NOT NULL CHECK(json_valid(payload)),
        applied INTEGER NOT NULL DEFAULT 0 CHECK(applied IN (0,1)))""",
)


LEARNING = (
    """CREATE TABLE learning_quizzes (
        id TEXT PRIMARY KEY,
        language TEXT NOT NULL CHECK(language IN ('python','java')),
        goal_id INTEGER REFERENCES goals(id) ON DELETE SET NULL,
        items TEXT NOT NULL CHECK(json_valid(items) AND json_type(items)='array'),
        result TEXT CHECK(result IS NULL OR (json_valid(result) AND json_type(result)='object'))
    )""",
    """CREATE INDEX learning_evidence ON student_events(topic,id DESC)
       WHERE kind='assessment' AND source='skill'""",
)


def upgrade_v1(db):
    names = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    if names:
        if not LEGACY.keys() <= names:
            raise UniMateError("Unrecognized legacy schema. Migration cancelled.")
        for table, required in LEGACY.items():
            columns = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
            if not required <= columns:
                raise UniMateError(f"Incompatible legacy {table} schema. Migration cancelled.")
    for statement in BASE + UPGRADE:
        db.execute(statement)


def migrate(db):
    # Recheck after acquiring the writer lock in case a second CLI started first.
    if db.execute("PRAGMA user_version").fetchone()[0] == VERSION:
        return
    with db:
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == VERSION:
            return
        if version == 0:
            upgrade_v1(db)
        elif version not in (2, 3):
            raise UniMateError(f"Unsupported database schema version {version}.")
        if version < 3:
            for statement in SCHEDULING:
                db.execute(statement)
            for operation in ("INSERT", "UPDATE"):
                db.execute(f"DROP TRIGGER IF EXISTS validate_task_{operation}")
                db.execute(f"CREATE TRIGGER validate_task_{operation} BEFORE {operation} ON tasks " + TASK_GUARD)
        for statement in LEARNING:
            db.execute(statement)
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise UniMateError("Foreign key integrity check failed. Migration rolled back.")
        db.execute(f"PRAGMA user_version={VERSION}")
