"""Calibrate evidence sufficiency from tuning positives and separate negatives only."""
import json
import argparse
import tempfile
from pathlib import Path

from tests.rag_evaluation import DATA, retrieval_languages
from unimate.knowledge import Knowledge
from unimate.runtime import Ollama, Settings
from unimate.store import Store

NEGATIVES = Path(__file__).with_name("rag_calibration.json")


def choose_threshold(rows):
    """Maximize negative rejection subject to accepting every tuning positive."""
    positives = [r["top_score"] for r in rows if r["relevant"]]
    negatives = [r["top_score"] for r in rows if not r["relevant"]]
    minimum_positive, maximum_negative = min(positives), max(negatives)
    threshold = ((minimum_positive + maximum_negative) / 2
                 if maximum_negative < minimum_positive else minimum_positive)
    return {"threshold": threshold, "positive_count": len(positives),
            "negative_count": len(negatives),
            "true_accept": sum(s >= threshold for s in positives),
            "false_reject": sum(s < threshold for s in positives),
            "true_reject": sum(s < threshold for s in negatives),
            "false_accept": sum(s >= threshold for s in negatives),
            "min_positive": minimum_positive, "max_negative": maximum_negative}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--calibration", type=Path, default=NEGATIVES)
    parser.add_argument("--output", type=Path, default=Path("archive/evaluations/EVALUATION.phase5.3-calibration.json"))
    parser.add_argument("--data", type=Path, help="Use an already ingested data directory")
    args = parser.parse_args()
    configured = Settings.load()
    dataset = json.loads(DATA.read_text(encoding="utf-8"))["tuning"]
    negatives = json.loads(args.calibration.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as directory:
        data = args.data or Path(directory)
        settings = Settings(data, configured.url, configured.model,
                            configured.embedding, configured.timeout)
        runtime = Ollama(settings)
        store = Store(settings.data)
        try:
            knowledge = Knowledge(store, runtime)
            if args.data is None:
                knowledge.ingest()
            rows = []
            for item in dataset:
                for language in retrieval_languages(item):
                    hits = knowledge.rank(item["question"], language, limit=5)
                    expected = [s for s in item["sources"] if s.startswith(language + "/")]
                    rows.append({"id":item["id"], "origin":"tuning", "language":language,
                                 "relevant":bool(expected), "expected":expected,
                                 "top_source":hits[0]["source"],
                                 "top_score":hits[0]["score"],
                                 "top_dense":hits[0]["dense_score"],
                                 "top_lexical":hits[0]["lexical_score"]})
            for item in negatives:
                hit = knowledge.rank(item["question"], item["language"], limit=1)[0]
                rows.append({"id":item["id"], "origin":"calibration", "language":item["language"],
                             "relevant":False, "expected":[],
                             "top_source":hit["source"], "top_score":hit["score"],
                             "top_dense":hit["dense_score"],
                             "top_lexical":hit["lexical_score"]})
        finally:
            store.db.close()
    calibration_rows = [row for row in rows if row["relevant"] or row["origin"] == "calibration"]
    result = {"method":"Midpoint between maximum independent negative and minimum positive tuning top score when separated; otherwise minimum positive to preserve tuning recall. Original tuning out-of-knowledge rows are observations, not calibration negatives.",
              "calibration":choose_threshold(calibration_rows), "rows":rows}
    args.output.write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["calibration"], indent=2))


if __name__ == "__main__":
    main()
