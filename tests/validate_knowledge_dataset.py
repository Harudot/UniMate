"""Deterministic validation for the supplied Markdown knowledge dataset."""
import json
import re
from pathlib import Path

from unimate.knowledge import chunk_text

ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE = ROOT / "knowledge"
MANIFEST = KNOWLEDGE / "MANIFEST.json"
REQUIRED = ("Language", "Version", "Difficulty", "Category", "Prerequisites", "Source", "Verification")


def metadata(text):
    head = text.split("\n## ", 1)[0]
    return {m.group(1): m.group(2).strip()
            for m in re.finditer(r"^([A-Za-z]+):\s*(.+)$", head, re.MULTILINE)}


def validate():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    listed = manifest["documents"]
    errors, document_hashes, passage_hashes = [], {}, {}
    if manifest.get("total_documents") != len(listed):
        errors.append("Manifest total_documents does not match its document list.")
    if len({item["file"] for item in listed}) != len(listed):
        errors.append("Manifest contains duplicate file paths.")

    for item in listed:
        relative = Path(item["file"])
        path = (KNOWLEDGE / relative).resolve()
        if KNOWLEDGE.resolve() not in path.parents or not path.is_file():
            errors.append(f"Missing or unsafe manifest file: {item['file']}")
            continue
        text = path.read_text(encoding="utf-8-sig")
        meta = metadata(text)
        if not text.startswith("# "):
            errors.append(f"Missing H1: {item['file']}")
        if text.count("```") % 2:
            errors.append(f"Unbalanced Markdown fence: {item['file']}")
        for field in REQUIRED:
            if not meta.get(field):
                errors.append(f"Missing {field}: {item['file']}")
        expected_language = relative.parts[0].title()
        if meta.get("Language") != expected_language or item.get("language") != expected_language:
            errors.append(f"Language metadata mismatch: {item['file']}")
        if meta.get("Version") != item.get("version") or meta.get("Difficulty") != item.get("difficulty"):
            errors.append(f"Version/difficulty metadata mismatch: {item['file']}")
        urls = [url.strip() for url in re.findall(r"https://.*?(?=,\s+https://|$)", meta.get("Source", ""))]
        if not urls or set(urls) != set(item.get("sources", [])):
            errors.append(f"Source metadata mismatch: {item['file']}")
        normalized = " ".join(text.split()).casefold()
        if normalized in document_hashes:
            errors.append(f"Duplicate documents: {document_hashes[normalized]} and {item['file']}")
        document_hashes[normalized] = item["file"]

    all_documents = sorted(p for language in ("python", "java")
                           for p in (KNOWLEDGE / language).glob("*.md"))
    references = []
    for path in all_documents:
        text = path.read_text(encoding="utf-8-sig")
        chunks = list(chunk_text(text))
        if chunks != list(chunk_text(text)) or not chunks:
            errors.append(f"Unstable or empty chunking: {path.relative_to(KNOWLEDGE).as_posix()}")
        for ordinal, chunk in enumerate(chunks, 1):
            reference = f"{path.relative_to(KNOWLEDGE).as_posix()}#{ordinal}"
            references.append(reference)
            if chunk.count("```") % 2:
                errors.append(f"Code fence split at {reference}")
            normalized = " ".join(chunk.split()).casefold()
            if normalized in passage_hashes:
                errors.append(f"Duplicate passages: {passage_hashes[normalized]} and {reference}")
            passage_hashes[normalized] = reference
    if len(references) != len(set(references)):
        errors.append("Stable source references are not unique.")
    return {"valid":not errors, "manifest_documents":len(listed),
            "preserved_documents":len(all_documents)-len(listed),
            "total_documents":len(all_documents), "chunks":len(references),
            "source_references":len(references), "errors":errors}


def main():
    result = validate()
    Path("archive/evaluations/KNOWLEDGE_VALIDATION.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    if not result["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
