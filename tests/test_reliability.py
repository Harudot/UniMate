import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.error import URLError
from unittest.mock import patch

from unimate.migrations import VERSION
from unimate.reliability import database_report, verified_backup, verified_restore
from unimate.runtime import Ollama, Settings, UniMateError
from unimate.store import Store

ROOT = Path(__file__).resolve().parents[1]


class DatabaseReliabilityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_backup_and_isolated_restore_preserve_consistent_snapshot(self):
        source_dir = self.root / "source"
        source = Store(source_dir)
        self.addCleanup(source.db.close)
        source.student.update_profile({"preferred_language": "Java"})
        task = source.add("Backup task", "2026-12-01", request_id="backup-task")
        goal = source.student.save_goal({
            "title": "Backup goal", "category": "learning", "cadence": "once",
            "target_date": "2026-12-02", "criteria": "Restore verified data."})
        source.student.link(goal["id"], task["id"])

        backup = self.root / "snapshots" / "student.sqlite3"
        backup_report = verified_backup(source.db, backup)
        self.assertEqual((backup_report["integrity"], backup_report["foreign_keys"]), ("ok", "ok"))
        source.add("Created after backup", "2026-12-03")

        restored_dir = self.root / "restored"
        restore_report = verified_restore(backup, restored_dir)
        self.assertEqual(restore_report["schema_version"], VERSION)
        restored = Store(restored_dir)
        try:
            self.assertEqual([item["title"] for item in restored.list()], ["Backup task"])
            self.assertEqual(restored.student.profile()["preferred_language"], "java")
            self.assertEqual(restored.student.goal(goal["id"])["task_ids"], [task["id"]])
            self.assertEqual(database_report(restored.db)["foreign_keys"], "ok")
        finally:
            restored.db.close()

    def test_backup_never_overwrites_and_restore_failure_leaves_no_database(self):
        store = Store(self.root / "source")
        self.addCleanup(store.db.close)
        backup = self.root / "backup.sqlite3"
        verified_backup(store.db, backup)
        with self.assertRaisesRegex(UniMateError, "Refusing to overwrite"):
            verified_backup(store.db, backup)
        corrupt = self.root / "corrupt.sqlite3"
        corrupt.write_bytes(b"not a sqlite database")
        destination = self.root / "failed-restore"
        with self.assertRaisesRegex(UniMateError, "could not read or validate"):
            verified_restore(corrupt, destination)
        self.assertFalse((destination / "unimate.sqlite3").exists())

    def test_foreign_key_violation_is_reported(self):
        directory = self.root / "invalid"
        store = Store(directory)
        store.db.close()
        db = sqlite3.connect(directory / "unimate.sqlite3")
        try:
            db.execute("PRAGMA foreign_keys=OFF")
            db.execute("INSERT INTO goal_tasks(goal_id,task_id) VALUES(999,999)")
            db.commit()
        finally:
            db.close()
        db = sqlite3.connect(directory / "unimate.sqlite3")
        try:
            with self.assertRaisesRegex(UniMateError, "foreign-key check"):
                database_report(db)
        finally:
            db.close()

    def test_restore_migrates_compatible_v1_copy_and_preserves_record(self):
        legacy = self.root / "legacy.sqlite3"
        db = sqlite3.connect(legacy)
        try:
            db.executescript("""
                CREATE TABLE tasks(id INTEGER PRIMARY KEY,title TEXT NOT NULL,scheduled_date TEXT NOT NULL,
                    due_date TEXT,status TEXT NOT NULL DEFAULT 'pending',request_id TEXT UNIQUE);
                CREATE TABLE documents(source TEXT PRIMARY KEY,language TEXT NOT NULL,digest TEXT NOT NULL,model TEXT NOT NULL);
                CREATE TABLE chunks(source TEXT NOT NULL REFERENCES documents(source) ON DELETE CASCADE,
                    ordinal INTEGER NOT NULL,body TEXT NOT NULL,vector BLOB NOT NULL,PRIMARY KEY(source,ordinal));
                INSERT INTO tasks VALUES(7,'Legacy task','2026-12-01',NULL,'pending','legacy-key');
            """)
            db.commit()
        finally:
            db.close()
        destination = self.root / "legacy-restored"
        report = verified_restore(legacy, destination)
        self.assertEqual(report["schema_version"], VERSION)
        restored = Store(destination)
        try:
            self.assertEqual(restored.list()[0]["id"], 7)
            self.assertEqual(restored.list()[0]["title"], "Legacy task")
        finally:
            restored.db.close()

    def test_request_id_recovers_safely_across_restart(self):
        directory = self.root / "restart"
        first = Store(directory)
        original = first.add("Retry-safe task", "2026-12-01", request_id="stable-operation")
        first.db.close()
        second = Store(directory)
        try:
            repeated = second.add("Retry-safe task", "2026-12-01", request_id="stable-operation")
            self.assertEqual(repeated, original)
            self.assertEqual(len(second.list()), 1)
        finally:
            second.db.close()

    def test_database_cli_backup_check_and_isolated_restore(self):
        source = self.root / "cli-source"
        backup = self.root / "cli-backup.sqlite3"
        restored = self.root / "cli-restored"
        env = {**os.environ, "UNIMATE_DATA": str(source), "PYTHONUTF8": "1"}

        def run(*args):
            completed = subprocess.run(
                [sys.executable, "-m", "unimate", *args], cwd=ROOT, env=env,
                text=True, capture_output=True, timeout=20, check=True)
            return json.loads(completed.stdout) if completed.stdout.lstrip().startswith("{") else completed.stdout

        run("seed-demo")
        self.assertEqual(run("database", "check")["integrity"], "ok")
        self.assertEqual(run("database", "backup", str(backup))["foreign_keys"], "ok")
        report = run("database", "restore", str(backup), "--to", str(restored))
        self.assertEqual(report["schema_version"], VERSION)
        restored_store = Store(restored)
        try:
            self.assertEqual(len(restored_store.list()), 2)
        finally:
            restored_store.db.close()


class ModelReliabilityTests(unittest.TestCase):
    def setUp(self):
        self.settings = Settings(Path("unused"), "http://127.0.0.1:11434", "qwen3.5:4b",
                                 "qwen3-embedding:4b", 3, 8192)
        self.runtime = Ollama(self.settings)

    def test_unavailable_timeout_and_embedding_errors_are_actionable(self):
        with patch("unimate.runtime.urlopen", side_effect=URLError("connection refused")):
            with self.assertRaisesRegex(UniMateError, "is unavailable"):
                self.runtime.models()
        with patch("unimate.runtime.urlopen", side_effect=TimeoutError("slow model")):
            with self.assertRaisesRegex(UniMateError, "timed out after 3 seconds"):
                self.runtime.chat([{"role": "user", "content": "Hello"}])
        with patch.object(self.runtime, "request", side_effect=UniMateError("model not found")):
            with self.assertRaisesRegex(UniMateError, "Embedding model qwen3-embedding:4b"):
                self.runtime.embed(["Java arrays"])


if __name__ == "__main__":
    unittest.main()
