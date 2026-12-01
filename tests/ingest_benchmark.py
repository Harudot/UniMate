"""Measure real corpus ingestion while verifying non-knowledge rows are preserved."""
import json
import time

from unimate.knowledge import Knowledge
from unimate.runtime import Ollama, Settings
from unimate.store import Store


def counts(db):
    excluded = {"documents", "chunks", "sqlite_sequence"}
    tables = [row[0] for row in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name") if row[0] not in excluded]
    return {table: db.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            for table in tables}


def main():
    settings = Settings.load()
    store = Store(settings.data)
    database = settings.data / "unimate.sqlite3"
    try:
        before, bytes_before = counts(store.db), database.stat().st_size
        start = time.perf_counter()
        ingest = Knowledge(store, Ollama(settings)).ingest()
        duration = time.perf_counter() - start
        store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        after = counts(store.db)
        if before != after:
            raise AssertionError({"student_rows_before":before, "student_rows_after":after})
        result = {"embedding_model":settings.embedding, "ingest":ingest,
                  "chunks":store.db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0],
                  "duration_seconds":round(duration, 3),
                  "database_bytes_before":bytes_before,
                  "database_bytes_after":database.stat().st_size,
                  "non_knowledge_rows_preserved":True}
    finally:
        store.db.close()
    with open("archive/evaluations/INGESTION.phase5-dataset.json", "w", encoding="utf-8") as output:
        json.dump(result, output, indent=2)
        output.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
