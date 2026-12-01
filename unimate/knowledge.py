"""Index a directory of UTF-8 Python/Java notes and retrieve grounded passages."""
import hashlib
import re
import struct
from pathlib import Path

from .runtime import UniMateError

DEFAULT_CORPUS = Path(__file__).resolve().parents[1] / "knowledge"
CHUNK_VERSION = b"markdown-sections-v2\0"
# Expanded-corpus calibration. The midpoint is the operating threshold; low/high
# boundaries expose insufficient/uncertain/strong states for diagnostics.
RELEVANCE_BANDS = {
    "python": {"low": 0.4996849090823829, "threshold": 0.590853348340388,
               "high": 0.6820217875983932},
    "java": {"low": 0.5278938036042642, "threshold": 0.6302285714172178,
             "high": 0.7325633392301714},
}
DEFAULT_RELEVANCE_SCORE = RELEVANCE_BANDS["python"]["threshold"]
_CALIBRATED = object()


def chunk_text(text, limit=1000):
    """Pack Markdown sections without splitting fenced code blocks."""
    text = text.strip()
    if not text:
        return
    blocks, current, in_fence = [], [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            if not in_fence and current:
                blocks.append("\n".join(current).strip())
                current = []
            current.append(line)
            in_fence = not in_fence
            if not in_fence:
                blocks.append("\n".join(current).strip())
                current = []
        elif not line.strip() and not in_fence:
            if current:
                blocks.append("\n".join(current).strip())
                current = []
        else:
            current.append(line)
    if current:
        blocks.append("\n".join(current).strip())

    chunk, heading = "", ""
    for block in filter(None, blocks):
        if re.match(r"^#{1,6}\s", block):
            if chunk and chunk.strip() == heading:
                chunk = chunk + "\n\n" + block
                heading = chunk
                continue
            if chunk:
                yield chunk
            heading, chunk = block.splitlines()[0], block
            continue
        prefix = heading + "\n\n" if heading and not chunk else ""
        candidate = (chunk + "\n\n" + block).strip() if chunk else prefix + block
        if len(candidate) <= limit:
            chunk = candidate
            continue
        if chunk and chunk.strip() != heading:
            yield chunk
        chunk = ""
        if block.startswith("```") and block.endswith("```"):
            # Code is more useful intact; the largest supplied block is only 1.25 KB.
            yield (heading + "\n\n" + block).strip() if heading else block
            continue
        remaining = block
        available = max(1, limit - len(heading) - 2) if heading else limit
        while len(remaining) > available:
            cut = remaining.rfind(" ", max(1, available // 2), available)
            if cut < 0:
                cut = available
            part, remaining = remaining[:cut].strip(), remaining[cut:].strip()
            yield ((heading + "\n\n") if heading else "") + part
        chunk = (((heading + "\n\n") if heading else "") + remaining).strip()
    if chunk:
        yield chunk


def pack(vector):
    return struct.pack(f"<{len(vector)}f", *vector)


def unpack(blob):
    return struct.unpack(f"<{len(blob)//4}f", blob)


class Knowledge:
    def __init__(self, store, runtime):
        self.db = store.db
        self.runtime = runtime
        self.model = runtime.settings.embedding

    def ingest(self, root=DEFAULT_CORPUS, force=False):
        root = Path(root)
        if not all((root / lang).is_dir() for lang in ("python", "java")):
            raise UniMateError("The corpus needs python/ and java/ directories.")
        existing = {r["source"]: (r["digest"], r["model"]) for r in self.db.execute("SELECT * FROM documents")}
        sources = set()
        updates = []
        for lang in ("python", "java"):
            for path in sorted((root / lang).rglob("*")):
                if not path.is_file() or path.suffix.lower() not in {".md", ".txt"}:
                    continue
                source = path.relative_to(root).as_posix()
                raw = path.read_bytes()
                # Chunking changes must invalidate otherwise unchanged source files.
                digest = hashlib.sha256(CHUNK_VERSION + raw).hexdigest()
                sources.add(source)
                if not force and existing.get(source) == (digest, self.model):
                    continue
                passages = list(chunk_text(raw.decode("utf-8-sig")))
                vectors = []
                for start in range(0, len(passages), 8):
                    vectors.extend(self.runtime.embed(passages[start:start+8]))
                updates.append((source, lang, digest, passages, vectors))
        with self.db:
            for source in existing.keys() - sources:
                self.db.execute("DELETE FROM documents WHERE source=?", (source,))
            for source, lang, digest, passages, vectors in updates:
                self.db.execute("DELETE FROM documents WHERE source=?", (source,))
                self.db.execute("INSERT INTO documents VALUES(?,?,?,?)", (source, lang, digest, self.model))
                self.db.executemany("INSERT INTO chunks VALUES(?,?,?,?)",
                                    [(source, n, body, pack(v)) for n, (body, v) in enumerate(zip(passages, vectors), 1)])
        return {"documents": len(sources), "updated": len(updates), "removed": len(existing.keys()-sources)}

    def rank(self, question, language=None, limit=3, *, source=None):
        """Return deterministic raw ranking with score components for evaluation."""
        args = [self.model]
        sql = """SELECT chunks.*,language FROM chunks JOIN documents USING(source) WHERE model=?"""
        if language:
            if language not in ("python", "java"):
                raise UniMateError("Choose Python or Java.")
            sql += " AND language=?"
            args.append(language)
        if source is not None:
            sql += " AND source=?"
            args.append(source)
        rows = self.db.execute(sql, args).fetchall()
        if not rows:
            raise UniMateError("No matching knowledge index. Run 'python -m unimate ingest'.")
        query = self.runtime.embed(["Instruct: Retrieve passages that answer this programming question.\nQuery: " + question])[0]
        words = set(re.findall(r"[a-z0-9_]+", question.lower()))
        ranked = []
        for row in rows:
            vector = unpack(row["vector"])
            if len(vector) != len(query):
                raise UniMateError("Embedding dimensions changed. Run 'python -m unimate ingest --force'.")
            cosine = sum(a*b for a, b in zip(query, vector))
            terms = set(re.findall(r"[a-z0-9_]+", row["body"].lower()))
            lexical = len(words & terms) / max(1, len(words))
            score = cosine + 0.12 * lexical
            ranked.append((score, cosine, lexical, row["source"], row["ordinal"], row["body"]))
        ranked.sort(key=lambda item: (-item[0], item[3], item[4]))
        result, seen = [], set()
        for score, cosine, lexical, source_name, ordinal, body in ranked:
            fingerprint = " ".join(body.split()).casefold()
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            result.append({"source": f"{source_name}#{ordinal}", "text": body,
                           "score": score, "dense_score": cosine,
                           "lexical_score": lexical})
            if len(result) == limit:
                break
        return result

    def evidence_state(self, ranked, language):
        if not ranked:
            return "insufficient"
        bands = RELEVANCE_BANDS.get(language)
        if bands is None:
            return "uncertain"
        score = ranked[0]["score"]
        if score >= bands["high"]:
            return "strong"
        if score < bands["low"]:
            return "insufficient"
        return "uncertain"

    def retrieve(self, question, language=None, limit=3, *, source=None, min_score=_CALIBRATED):
        ranked = self.rank(question, language, limit, source=source)
        if min_score is _CALIBRATED:
            threshold = RELEVANCE_BANDS.get(language, {}).get("threshold", DEFAULT_RELEVANCE_SCORE)
            if not ranked or ranked[0]["score"] < threshold:
                ranked = []
        elif min_score is not None:
            ranked = [item for item in ranked if item["score"] >= min_score]
        return [{"source": item["source"], "text": item["text"]} for item in ranked]

    def retrieve_comparison(self, question, limit=3, *, min_score=_CALIBRATED):
        """Require sufficient, language-filtered evidence from Python and Java."""
        groups = [self.retrieve(question, language, limit, min_score=min_score)
                  for language in ("python", "java")]
        if any(not group for group in groups):
            return []
        merged = []
        for rank_index in range(limit):
            for group in groups:
                if rank_index < len(group) and group[rank_index]["source"] not in {x["source"] for x in merged}:
                    merged.append(group[rank_index])
        return merged
