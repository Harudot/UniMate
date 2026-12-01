"""Read only student-selected files. No model-supplied filesystem paths."""
import csv
import io
import math
import shutil
import statistics
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .runtime import UniMateError


@dataclass(frozen=True)
class Attachment:
    name: str
    text: str
    kind: str
    pages: tuple = ()


def pdf_binary():
    exe = shutil.which("pdftotext")
    if exe:
        return exe
    git = shutil.which("git")
    if git:
        candidate = Path(git).resolve().parents[1] / "mingw64/bin/pdftotext.exe"
        if candidate.is_file():
            return str(candidate)
    raise UniMateError("PDF input needs Poppler pdftotext on PATH. You can also attach UTF-8 text.")


def load_file(path):
    path = Path(path).resolve()
    if not path.is_file() or path.stat().st_size > 2_000_000:
        raise UniMateError("Choose a file up to 2 MB.")
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        try:
            result = subprocess.run([pdf_binary(), "-enc", "UTF-8", "-layout", str(path), "-"],
                                    capture_output=True, timeout=20, check=False)
        except subprocess.TimeoutExpired as exc:
            raise UniMateError("PDF extraction timed out.") from exc
        if result.returncode:
            raise UniMateError("Could not read this PDF. Check encryption or provide the text.")
        pages = tuple(result.stdout.decode("utf-8").split("\f"))
        if pages and not pages[-1].strip():
            pages = pages[:-1]
        text = "\n".join(f"[Page {number}]\n{content}" for number, content in enumerate(pages, 1))
    elif suffix in (".md", ".txt", ".csv"):
        text = path.read_text(encoding="utf-8-sig")
    else:
        raise UniMateError("Supported attachments: PDF, TXT, MD and CSV.")
    if not text.strip() or len(text) > 250_000:
        raise UniMateError("Provide 1 to 250,000 characters of readable text. Scanned PDFs need OCR first.")
    return Attachment(path.name, text, "csv" if suffix == ".csv" else "document",
                      tuple(pages) if suffix == ".pdf" else ())


def analyze_csv(file, column=None):
    if not file or file.kind != "csv":
        raise UniMateError("Attach a CSV file to analyze.")
    reader = csv.reader(io.StringIO(file.text, newline=""), strict=True)
    try:
        header = [s.strip() for s in next(reader, [])]
        if not header or not all(header) or len(header) != len(set(header)):
            raise UniMateError("CSV column names must be non-empty and unique.")
        if column is not None and column not in header:
            raise UniMateError("Unknown column. Available columns: " + ", ".join(header))
        selected = [column] if column is not None else header
        values = {key: [] for key in selected}
        missing = dict.fromkeys(selected, 0)
        non_numeric = dict.fromkeys(selected, 0)
        indexes = {key: index for index, key in enumerate(header) if key in values}
        count = 0
        for row in reader:
            if not row:
                continue
            if len(row) != len(header):
                raise UniMateError(f"Wrong number of fields on CSV line {reader.line_num}.")
            count += 1
            for key, index in indexes.items():
                value = row[index].strip()
                if not value:
                    missing[key] += 1
                    continue
                try:
                    number = float(value)
                except ValueError:
                    non_numeric[key] += 1
                    continue
                if not math.isfinite(number):
                    non_numeric[key] += 1
                else:
                    values[key].append(number)
        stats = {}
        for key, numbers in values.items():
            stats[key] = {"numeric": len(numbers), "missing": missing[key], "non_numeric": non_numeric[key]}
            if numbers:
                stats[key].update(min=min(numbers), max=max(numbers), mean=statistics.mean(numbers))
        return {"file": file.name, "rows": count, "columns": stats}
    except csv.Error as exc:
        raise UniMateError(f"Invalid CSV: {exc}") from exc
