"""Compare a small deterministic retrieval set on expanded tuning/calibration only."""
import json
import math
import re
import statistics
import time
from collections import Counter
from pathlib import Path

from tests.rag_evaluation import rank_metrics, retrieval_languages, round_robin
from unimate.knowledge import unpack
from unimate.runtime import Ollama, Settings
from unimate.store import Store

DATA = Path(__file__).with_name("rag_eval_expanded.json")
METHODS = ("hybrid", "dense", "bm25", "rrf")


def tokens(text):
    return re.findall(r"[a-z0-9_]+", text.casefold())


class ExperimentalRetriever:
    def __init__(self, store, runtime):
        self.runtime = runtime
        self.model = runtime.settings.embedding
        self.rows = {}
        for language in ("python", "java"):
            rows = store.db.execute("""SELECT chunks.* FROM chunks JOIN documents USING(source)
                WHERE model=? AND language=? ORDER BY source,ordinal""", (self.model, language)).fetchall()
            self.rows[language] = [{"source":f"{r['source']}#{r['ordinal']}", "text":r["body"],
                                    "vector":unpack(r["vector"]), "tokens":tokens(r["body"])} for r in rows]

    def rank_all(self, question, language, limit=5):
        rows, query_terms = self.rows[language], tokens(question)
        query_vector = self.runtime.embed(["Instruct: Retrieve passages that answer this programming question.\nQuery: " + question])[0]
        document_frequency = Counter(term for term in set(query_terms)
                                     for row in rows if term in set(row["tokens"]))
        average_length = sum(len(r["tokens"]) for r in rows) / max(1, len(rows))
        scored = []
        for row in rows:
            dense = sum(a*b for a, b in zip(query_vector, row["vector"]))
            term_set = set(row["tokens"])
            lexical = len(set(query_terms) & term_set) / max(1, len(set(query_terms)))
            counts = Counter(row["tokens"])
            bm25 = 0.0
            for term in set(query_terms):
                frequency = counts[term]
                if not frequency:
                    continue
                df = document_frequency[term]
                inverse = math.log(1 + (len(rows) - df + 0.5) / (df + 0.5))
                denominator = frequency + 1.5 * (1 - 0.75 + 0.75 * len(row["tokens"]) / average_length)
                bm25 += inverse * frequency * 2.5 / denominator
            scored.append({**row, "dense":dense, "bm25":bm25,
                           "hybrid":dense + 0.12 * lexical})
        dense_order = sorted(scored, key=lambda x:(-x["dense"], x["source"]))
        bm25_order = sorted(scored, key=lambda x:(-x["bm25"], x["source"]))
        dense_rank = {x["source"]:i for i,x in enumerate(dense_order,1)}
        bm25_rank = {x["source"]:i for i,x in enumerate(bm25_order,1)}
        for row in scored:
            row["rrf"] = 1/(60+dense_rank[row["source"]]) + 1/(60+bm25_rank[row["source"]])
        return {method:sorted(scored, key=lambda x,m=method:(-x[m], x["source"]))[:limit]
                for method in METHODS}


def source_ranks(result_sets):
    return round_robin([[{"source":x["source"]} for x in hits] for hits in result_sets])


def evaluate(records, retriever):
    by_method = {method:[] for method in METHODS}
    score_rows, latencies = [], []
    for item in records:
        started = time.perf_counter()
        ranked_languages = [retriever.rank_all(item["question"], language) for language in retrieval_languages(item)]
        latencies.append((time.perf_counter()-started)*1000)
        for method in METHODS:
            sets = [ranking[method] for ranking in ranked_languages]
            ranked = source_ranks(sets)
            by_method[method].append({"id":item["id"], "expected":item["sources"], "ranked":ranked})
        for language, ranking in zip(retrieval_languages(item), ranked_languages):
            score_rows.append({"id":item["id"], "language":language,
                               "relevant":any(s.startswith(language+"/") for s in item["sources"]),
                               "scores":{method:ranking[method][0][method] for method in METHODS}})
    results = {}
    for method, rows in by_method.items():
        positive = [r for r in rows if r["expected"]]
        comparison = [r for r,item in zip(rows,records) if len(retrieval_languages(item))==2]
        results[method] = {"metrics":rank_metrics(positive),
            "comparison_all_at_5":sum(set(r["expected"]) <= set(r["ranked"][:5]) for r in comparison),
            "comparison_count":len(comparison)}
    return results, score_rows, {"median":statistics.median(latencies),
                                "p95":sorted(latencies)[int(.95*(len(latencies)-1))]}


def calibrate(rows, method, language):
    selected = [(r["scores"][method], r["relevant"]) for r in rows if r["language"] == language]
    values = sorted(set(score for score,_ in selected))
    candidates = [values[0]-1e-12] + [(a+b)/2 for a,b in zip(values,values[1:])] + [values[-1]+1e-12]
    choices = []
    for threshold in candidates:
        tp=sum(score>=threshold and relevant for score,relevant in selected)
        fn=sum(score<threshold and relevant for score,relevant in selected)
        tn=sum(score<threshold and not relevant for score,relevant in selected)
        fp=sum(score>=threshold and not relevant for score,relevant in selected)
        tpr=tp/max(1,tp+fn); tnr=tn/max(1,tn+fp)
        choices.append(((tpr+tnr)/2, -fn, -fp, threshold, tp,fn,tn,fp))
    _,_,_,threshold,tp,fn,tn,fp=max(choices)
    positives=[score for score,relevant in selected if relevant]
    negatives=[score for score,relevant in selected if not relevant]
    return {"threshold":threshold,"tp":tp,"fn":fn,"tn":tn,"fp":fp,
            "positive_min":min(positives),"negative_max":max(negatives)}


def main():
    dataset=json.loads(DATA.read_text(encoding="utf-8"))
    settings=Settings.load(); store=Store(settings.data)
    try:
        retriever=ExperimentalRetriever(store,Ollama(settings))
        tuning,tuning_scores,latency=evaluate(dataset["tuning"],retriever)
        calibration,calibration_scores,_=evaluate(dataset["calibration"],retriever)
    finally:
        store.db.close()
    selected=max(METHODS,key=lambda m:(tuning[m]["metrics"]["hit@1"],
                                       tuning[m]["metrics"]["mrr"],
                                       tuning[m]["metrics"]["hit@3"],-METHODS.index(m)))
    result={"methods":list(METHODS),"selection_split":"tuning only","tuning":tuning,
            "calibration_raw":calibration,"selected_method":selected,
            "thresholds":{language:calibrate(calibration_scores,selected,language)
                          for language in ("python","java")},
            "tuning_latency_ms":latency,"tuning_scores":tuning_scores,
            "calibration_scores":calibration_scores}
    Path("archive/evaluations/EVALUATION.expanded-experiments.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"tuning":tuning,"selected_method":selected,
                      "thresholds":result["thresholds"],"latency_ms":latency},indent=2))


if __name__ == "__main__":
    main()
