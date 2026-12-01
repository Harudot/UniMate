"""One-shot expanded final evaluation using the selected production retriever."""
import hashlib
import json
import os
from pathlib import Path

from tests.rag_evaluation import evaluate
from unimate.knowledge import Knowledge, RELEVANCE_BANDS
from unimate.runtime import Ollama, Settings
from unimate.store import Store

DATA = Path(__file__).with_name("rag_eval_expanded.json")


def main():
    dataset = json.loads(DATA.read_text(encoding="utf-8"))
    settings = Settings.load()
    store = Store(settings.data)
    try:
        knowledge = Knowledge(store, Ollama(settings))
        result = {"schema_version":1, "dataset_sha256":hashlib.sha256(DATA.read_bytes()).hexdigest(),
                  "model":settings.embedding, "ranking":"existing dense + 0.12 lexical hybrid",
                  "sufficiency":"language-specific query-level midpoint thresholds",
                  "relevance_bands":RELEVANCE_BANDS,
                  "corpus":{"documents":store.db.execute("SELECT COUNT(*) FROM documents").fetchone()[0],
                            "chunks":store.db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]},
                  "tuning":evaluate(dataset["tuning"], knowledge),
                  "calibration":evaluate(dataset["calibration"], knowledge),
                  "final":evaluate(dataset["final"], knowledge)}
    finally:
        store.db.close()
    output = Path(os.getenv("UNIMATE_EVALUATION_OUTPUT", "archive/evaluations/EVALUATION.expanded-optimized.json"))
    output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    summary={split:{"raw":result[split]["raw_metrics"],"accepted":result[split]["metrics"],
                    "errors":result[split]["errors"],"unknown":result[split]["out_of_knowledge"],
                    "comparison":result[split]["comparison"],"latency_ms":result[split]["latency_ms"]}
             for split in ("tuning","calibration","final")}
    print(json.dumps(summary,indent=2))


if __name__ == "__main__":
    main()
