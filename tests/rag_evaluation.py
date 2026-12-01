"""Reproducible real-embedding retrieval evaluation. Run: python -m tests.rag_evaluation."""
import json
import hashlib
import argparse
import statistics
import tempfile
import time
from pathlib import Path

from unimate.knowledge import RELEVANCE_BANDS, Knowledge
from unimate.runtime import Ollama, Settings
from unimate.store import Store

DATA = Path(__file__).with_name("rag_eval.json")


def rank_metrics(rows, key="ranked"):
    """Pure deterministic metrics from expected source sets and ranked source IDs."""
    n = len(rows)
    result = {f"hit@{k}": sum(any(s in x["expected"] for s in x[key][:k])
                                for x in rows) / n for k in (1, 3, 5)}
    result["mrr"] = sum(next((1 / i for i, s in enumerate(x[key], 1)
                              if s in x["expected"]), 0) for x in rows) / n
    return result


def round_robin(result_sets, limit=5):
    """Merge ranks deterministically, preserving language order and removing sources."""
    ranked = []
    for rank in range(limit):
        for hits in result_sets:
            if rank < len(hits):
                source = hits[rank]["source"].split("#", 1)[0]
                if source not in ranked:
                    ranked.append(source)
    return ranked


def retrieval_languages(item):
    return tuple(item.get("languages", (item.get("language"),)))


def evaluate(records, knowledge):
    rows, latencies = [], []
    for item in records:
        start = time.perf_counter()
        languages = retrieval_languages(item)
        result_sets = [knowledge.rank(item["question"], language, limit=5)
                       for language in languages]
        latencies.append((time.perf_counter() - start) * 1000)
        raw_ranked = round_robin(result_sets)
        accepted_sets = []
        for language, hits in zip(languages, result_sets):
            bands = RELEVANCE_BANDS[language]
            accepted_sets.append(hits if hits and hits[0]["score"] >= bands["threshold"] else [])
        accepted_ranked = ([] if len(languages) == 2 and any(not hits for hits in accepted_sets)
                           else round_robin(accepted_sets))
        raw_expected_found = len(set(item["sources"]) & set(raw_ranked[:5]))
        expected_found = len(set(item["sources"]) & set(accepted_ranked[:5]))
        rows.append({"id": item["id"], "expected": item["sources"],
                     "raw_ranked": raw_ranked, "ranked": accepted_ranked,
                     "top_scores": [hits[0]["score"] if hits else None for hits in result_sets],
                     "languages": list(languages), "retrieval_calls": len(result_sets),
                     "raw_expected_found_at_5": raw_expected_found,
                     "expected_found_at_5": expected_found,
                     "latency_ms": round(latencies[-1], 2)})
    positive = [r for r in rows if r["expected"]]
    negative = [r for r in rows if not r["expected"]]
    comparison = [r for r in rows if len(r["languages"]) == 2]
    return {"raw_metrics": rank_metrics(positive, "raw_ranked"),
            "metrics": rank_metrics(positive),
            "errors": {"false_rejection_count": sum(not r["ranked"] for r in positive),
                       "false_rejection_rate": sum(not r["ranked"] for r in positive) / max(1, len(positive)),
                       "false_acceptance_count": sum(bool(r["ranked"]) for r in negative),
                       "false_acceptance_rate": sum(bool(r["ranked"]) for r in negative) / max(1, len(negative))},
            "out_of_knowledge": {"count": len(rows)-len(positive),
                "raw_retrieved_any": sum(bool(r["raw_ranked"]) for r in negative),
                "retrieved_any": sum(bool(r["ranked"]) for r in negative),
                "rejected": sum(not r["ranked"] for r in rows if not r["expected"])},
            "comparison": {"count": len(comparison),
                "raw_all_expected_at_5": sum(r["raw_expected_found_at_5"] == len(r["expected"])
                                              for r in comparison),
                "raw_expected_source_coverage_at_5": (sum(r["raw_expected_found_at_5"] for r in comparison) /
                    max(1, sum(len(r["expected"]) for r in comparison))),
                "all_expected_at_5": sum(r["expected_found_at_5"] == len(r["expected"])
                                          for r in comparison),
                "expected_source_coverage_at_5": (sum(r["expected_found_at_5"] for r in comparison) /
                    max(1, sum(len(r["expected"]) for r in comparison)))},
            "latency_ms": {"median": round(statistics.median(latencies), 2),
                           "p95": round(sorted(latencies)[int(.95*(len(latencies)-1))], 2)},
            "cases": rows}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="archive/evaluations/EVALUATION.phase5.2.json")
    parser.add_argument("--data", type=Path, help="Use an already ingested data directory")
    args = parser.parse_args()
    dataset = json.loads(DATA.read_text(encoding="utf-8"))
    all_items = dataset["tuning"] + dataset["held_out"]
    assert len(all_items) >= 30 and len({x["id"] for x in all_items}) == len(all_items)
    assert all("sources" in x and x["question"] for x in all_items)
    for split in ("tuning", "held_out"):
        for item in dataset[split]:
            assert item["type"] in {"direct","paraphrase","comparison","misleading_overlap","ambiguous","out_of_knowledge"}
            languages = retrieval_languages(item)
            assert languages and set(languages) <= {"python", "java"}
            assert len(languages) == len(set(languages))
            assert (len(languages) == 2) == (item["type"] == "comparison")
            assert bool(item["sources"]) == (item["type"] != "out_of_knowledge")
    configured = Settings.load()
    with tempfile.TemporaryDirectory() as directory:
        data = args.data or Path(directory)
        settings = Settings(data, configured.url, configured.model,
                            configured.embedding, configured.timeout)
        runtime = Ollama(settings)
        assert settings.embedding in runtime.models(), "Configured embedding model is unavailable"
        store = Store(settings.data)
        try:
            knowledge = Knowledge(store, runtime)
            ingest = (knowledge.ingest() if args.data is None else
                      {"documents":store.db.execute("SELECT COUNT(*) FROM documents").fetchone()[0],
                       "updated":0, "removed":0})
            documents = store.db.execute("SELECT source,digest FROM documents ORDER BY source").fetchall()
            corpus_hash = hashlib.sha256("\n".join(f"{r['source']}:{r['digest']}" for r in documents).encode()).hexdigest()
            chunk_count = store.db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
            result = {"schema_version": 1, "embedding_model": settings.embedding,
                      "dataset_sha256": hashlib.sha256(DATA.read_bytes()).hexdigest(),
                      "corpus": {**ingest, "chunks": chunk_count, "sha256": corpus_hash},
                      "method": "Per-language production retrieval; comparison results merged round-robin, Python then Java, deduplicated by source path.",
                      "relevance_threshold": RELEVANCE_BANDS,
                      "tuning": evaluate(dataset["tuning"], knowledge),
                      "held_out": evaluate(dataset["held_out"], knowledge)}
        finally:
            store.db.close()
    target = Path(args.output)
    target.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"embedding_model": result["embedding_model"],
                      "tuning": result["tuning"]["metrics"],
                      "held_out": result["held_out"]["metrics"],
                      "raw_held_out": result["held_out"]["raw_metrics"],
                      "errors": result["held_out"]["errors"],
                      "latency_ms": result["held_out"]["latency_ms"],
                      "out_of_knowledge": result["held_out"]["out_of_knowledge"],
                      "comparison": result["held_out"]["comparison"],
                      "details": str(target)}, indent=2))


if __name__ == "__main__":
    main()
