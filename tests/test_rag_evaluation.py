import unittest
import json
from pathlib import Path

from tests.rag_evaluation import evaluate, rank_metrics, round_robin


class FakeKnowledge:
    def __init__(self):
        self.calls = []

    def rank(self, question, language, limit=5):
        self.calls.append((question, language, limit))
        if language == "python":
            return [{"source":"python/lists.md#1","score":0.9}, {"source":"shared.md#1","score":0.8}]
        return [{"source":"java/collections.md#1","score":0.9}, {"source":"shared.md#2","score":0.8}]


class RagEvaluationTests(unittest.TestCase):
    def test_expanded_dataset_splits_and_sources_are_fixed_and_disjoint(self):
        root = Path(__file__).resolve().parents[1]
        dataset = json.loads((Path(__file__).with_name("rag_eval_expanded.json")).read_text(encoding="utf-8"))
        self.assertEqual({key:len(dataset[key]) for key in ("tuning","calibration","final")},
                         {"tuning":18,"calibration":12,"final":20})
        ids = [item["id"] for split in dataset.values() for item in split]
        self.assertEqual(len(ids), len(set(ids)))
        for split in dataset.values():
            for item in split:
                for source in item["sources"]:
                    self.assertTrue((root / "knowledge" / source).is_file(), source)

    def test_comparison_calls_each_language_once_and_merges_deterministically(self):
        knowledge = FakeKnowledge()
        record = {"id":"x", "type":"comparison", "languages":["python","java"],
                  "question":"Compare lists", "sources":["python/lists.md","java/collections.md"]}
        result = evaluate([record], knowledge)
        self.assertEqual(knowledge.calls, [("Compare lists","python",5),
                                           ("Compare lists","java",5)])
        self.assertEqual(result["cases"][0]["ranked"],
                         ["python/lists.md","java/collections.md","shared.md"])
        self.assertEqual(result["comparison"]["all_expected_at_5"], 1)

    def test_round_robin_deduplicates_stable_source_ids(self):
        merged = round_robin([[{"source":"a.md#1"},{"source":"same.md#1"}],
                              [{"source":"b.md#2"},{"source":"same.md#2"}]])
        self.assertEqual(merged, ["a.md","b.md","same.md"])

    def test_rank_metrics_use_first_relevant_rank(self):
        metrics = rank_metrics([
            {"expected":["a.md"], "ranked":["a.md","b.md"]},
            {"expected":["b.md"], "ranked":["x.md","b.md"]},
        ])
        self.assertEqual(metrics, {"hit@1":0.5, "hit@3":1.0, "hit@5":1.0,
                                   "mrr":0.75})

    def test_comparison_rejects_when_one_language_lacks_evidence(self):
        knowledge = FakeKnowledge()
        original = knowledge.rank
        knowledge.rank = lambda question, language, limit=5: ([] if language == "java" else original(question, language, limit))
        record = {"id":"x", "type":"comparison", "languages":["python","java"],
                  "question":"Compare lists", "sources":["python/lists.md","java/collections.md"]}
        result = evaluate([record], knowledge)
        self.assertEqual(result["cases"][0]["ranked"], [])
        self.assertEqual(result["errors"]["false_rejection_count"], 1)


if __name__ == "__main__":
    unittest.main()
