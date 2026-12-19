"""Builds the three upload files at the repository root, per SUBMISSION.md.

    python3 code/package.py

  code.zip            contents of code/ (no caches, frames, virtualenvs, dataset or generated CSV)
  output.csv          already written by code/main.py (checked here, never edited)
  chat_transcript.zip log.txt + agent-trace.zip at the archive root
"""
from __future__ import annotations
import csv, json, sys, zipfile
from pathlib import Path

CODE = Path(__file__).resolve().parent
ROOT = CODE.parent
EXCLUDE_DIRS = {"__pycache__", ".venv", "venv", "node_modules", ".llm_cache", ".frames", ".git", "dataset"}
EXCLUDE_FILES = {".env", "output.csv"}


def build_code_zip():
    out = ROOT / "code.zip"
    if out.exists():
        out.rename(ROOT / "code.previous.zip")
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(CODE.rglob("*")):
            rel = p.relative_to(CODE)
            if p.is_dir() or any(part in EXCLUDE_DIRS for part in rel.parts) or p.name in EXCLUDE_FILES:
                continue
            if p.suffix in (".pyc", ".zip"):
                continue
            z.write(p, rel.as_posix()); n += 1
    names = zipfile.ZipFile(out).namelist()
    for need in ("README.md", "main.py", "requirements.txt", "evaluation/evaluation.md", "evaluation/usage_report.md"):
        assert need in names, f"code.zip is missing {need}"
    assert any(x.startswith("traces/") for x in names), "code.zip has no agent traces"
    print(f"code.zip: {n} files")


def check_output():
    p = ROOT / "output.csv"
    rows = list(csv.reader(open(p, encoding="utf-8")))
    assert rows[0] == ["case_id", "allocations_json", "unallocated_budget_usd", "decision_metrics_json",
                       "creative_recommendations_json", "comparisons_json", "evidence_refs_json", "rationale"], "bad header"
    reqs = {r["case_id"] for r in csv.DictReader(open(ROOT / "dataset" / "marketing_requests.csv", encoding="utf-8"))}
    ids = [r[0] for r in rows[1:]]
    assert len(ids) == len(set(ids)) == len(reqs) and set(ids) == reqs, "case_id coverage mismatch"
    for r in rows[1:]:
        for i in (1, 3, 4, 5, 6):
            v = json.loads(r[i]); assert isinstance(v, list) and all(isinstance(x, dict) for x in v)
    assert b"\r\n" not in p.read_bytes(), "output.csv must use LF line endings"
    print(f"output.csv: {len(ids)} rows, header and JSON cells valid")


def build_transcript_zip():
    trace_dir = ROOT / "agent-trace"
    if not trace_dir.exists():
        print("agent-trace/ not found: skipped chat_transcript.zip"); return
    at = ROOT / "agent-trace.zip"
    with zipfile.ZipFile(at, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(trace_dir.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(ROOT).as_posix())
    ct = ROOT / "chat_transcript.zip"
    with zipfile.ZipFile(ct, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(ROOT / "log.txt", "log.txt")
        z.write(at, "agent-trace.zip")
    assert sorted(zipfile.ZipFile(ct).namelist()) == ["agent-trace.zip", "log.txt"]
    assert zipfile.ZipFile(at).testzip() is None
    print("chat_transcript.zip: log.txt + agent-trace.zip")


if __name__ == "__main__":
    check_output()
    build_code_zip()
    build_transcript_zip()
