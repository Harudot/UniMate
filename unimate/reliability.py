"""Verified, non-destructive SQLite backup and isolated restore helpers."""
from __future__ import annotations

import os
import sqlite3
import uuid
from pathlib import Path

from .migrations import VERSION, migrate
from .runtime import UniMateError

DATABASE_NAME = "unimate.sqlite3"
COMPATIBLE_VERSIONS = {0, 2, 3, VERSION}


def database_report(db: sqlite3.Connection) -> dict:
    """Run deterministic SQLite integrity and foreign-key validation."""
    try:
        integrity = [row[0] for row in db.execute("PRAGMA integrity_check")]
        foreign_keys = db.execute("PRAGMA foreign_key_check").fetchall()
        version = db.execute("PRAGMA user_version").fetchone()[0]
        tables = db.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchone()[0]
    except sqlite3.DatabaseError as exc:
        raise UniMateError("SQLite could not read or validate this database.") from exc
    if integrity != ["ok"]:
        raise UniMateError("SQLite integrity check failed: " + "; ".join(str(item) for item in integrity[:3]))
    if foreign_keys:
        raise UniMateError(f"SQLite foreign-key check found {len(foreign_keys)} violation(s).")
    if version not in COMPATIBLE_VERSIONS:
        raise UniMateError(f"Unsupported database schema version {version}.")
    return {"integrity": "ok", "foreign_keys": "ok", "schema_version": version, "tables": tables}


def _temporary_path(target: Path) -> Path:
    return target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")


def _publish_new_file(temporary: Path, target: Path) -> None:
    """Publish without intentionally overwriting an existing backup or database."""
    if target.exists():
        raise UniMateError(f"Refusing to overwrite existing file: {target}")
    try:
        os.link(temporary, target)
        try:
            temporary.unlink()
        except Exception:
            target.unlink(missing_ok=True)
            raise
    except FileExistsError as exc:
        raise UniMateError(f"Refusing to overwrite existing file: {target}") from exc
    except OSError:
        if target.exists():
            raise UniMateError(f"Refusing to overwrite existing file: {target}")
        temporary.rename(target)


def verified_backup(db: sqlite3.Connection, target) -> dict:
    """Create and verify a consistent SQLite snapshot without replacing files."""
    target = Path(target).resolve()
    source_row = db.execute("PRAGMA database_list").fetchone()
    source = Path(source_row[2]).resolve() if source_row and source_row[2] else None
    if source == target:
        raise UniMateError("Backup destination must differ from the active database.")
    if target.exists():
        raise UniMateError(f"Refusing to overwrite existing file: {target}")
    if db.in_transaction:
        raise UniMateError("Finish the active database transaction before creating a backup.")
    database_report(db)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = _temporary_path(target)
    destination = None
    check = None
    try:
        destination = sqlite3.connect(temporary)
        db.backup(destination)
        destination.close()
        destination = None
        check = sqlite3.connect(temporary)
        report = database_report(check)
        check.close()
        check = None
        _publish_new_file(temporary, target)
    except Exception:
        if destination is not None:
            destination.close()
        if check is not None:
            check.close()
        temporary.unlink(missing_ok=True)
        raise
    return {**report, "backup": str(target), "bytes": target.stat().st_size}


def verified_restore(backup, destination_directory) -> dict:
    """Restore a verified backup into a new data directory and migrate its copy."""
    backup = Path(backup).resolve()
    destination_directory = Path(destination_directory).resolve()
    target = destination_directory / DATABASE_NAME
    if not backup.is_file():
        raise UniMateError("Choose an existing SQLite backup file.")
    if target.exists():
        raise UniMateError("Restore requires a new data directory; existing databases are never overwritten.")
    destination_directory.mkdir(parents=True, exist_ok=True)
    temporary = _temporary_path(target)
    source = None
    restored = None
    try:
        source = sqlite3.connect(backup.as_uri() + "?mode=ro", uri=True)
        database_report(source)
        restored = sqlite3.connect(temporary)
        restored.execute("PRAGMA foreign_keys=ON")
        source.backup(restored)
        migrate(restored)
        report = database_report(restored)
        restored.close()
        restored = None
        source.close()
        source = None
        _publish_new_file(temporary, target)
    except Exception:
        if source is not None:
            source.close()
        if restored is not None:
            restored.close()
        temporary.unlink(missing_ok=True)
        raise
    return {**report, "restored_database": str(target), "bytes": target.stat().st_size}
