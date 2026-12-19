"""Entry point.

    python3 code/main.py                      # scored run -> ./output.csv (+ code/traces, code/runs)
    python3 code/main.py --requests dataset/sample_marketing_requests.csv --out code/runs/sample_output.csv
    python3 code/main.py --offline            # force the deterministic path (no LLM calls)

LLM settings come from the environment: ANTHROPIC_API_KEY or OPENAI_API_KEY, optional
LLM_PROVIDER, LLM_MODEL, LLM_BASE_URL, LLM_WORKERS (default 6).
"""
from __future__ import annotations
import argparse, csv, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent import data                       # noqa: E402
from agent.agent import run_case, OUT_COLS   # noqa: E402
from agent.llm import LLM                    # noqa: E402

CODE = Path(__file__).resolve().parent
ROOT = CODE.parent


def write_csv(rows: list[dict], path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(OUT_COLS)
        for r in rows:
            w.writerow([r["case_id"],
                        json.dumps(r["allocations_json"], ensure_ascii=False, separators=(",", ":")),
                        r["unallocated_budget_usd"],
                        json.dumps(r["decision_metrics_json"], ensure_ascii=False, separators=(",", ":")),
                        json.dumps(r["creative_recommendations_json"], ensure_ascii=False, separators=(",", ":")),
                        json.dumps(r["comparisons_json"], ensure_ascii=False, separators=(",", ":")),
                        json.dumps(r["evidence_refs_json"], ensure_ascii=False, separators=(",", ":")),
                        r["rationale"]])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--requests", default=str(data.DATASET / "marketing_requests.csv"))
    ap.add_argument("--out", default=str(ROOT / "output.csv"))
    ap.add_argument("--traces", default=str(CODE / "traces"))
    ap.add_argument("--offline", action="store_true", help="skip all LLM calls")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--cases", default="", help="comma-separated case_ids to run")
    a = ap.parse_args()

    reqs = data.load_requests(Path(a.requests))
    if a.cases:
        keep = set(a.cases.split(","))
        reqs = [r for r in reqs if r["case_id"] in keep]
    if a.limit:
        reqs = reqs[: a.limit]

    llm = None if a.offline else LLM()
    mode = "offline (deterministic tools only)"
    if llm and llm.enabled:
        ok, msg = llm.health_check()
        if not ok:
            print(f"[!] LLM health check failed ({llm.provider}/{llm.model}): {msg}\n"
                  f"    Fix the key/model (LLM_MODEL=...) or rerun with --offline.", file=sys.stderr)
            sys.exit(2)
        mode = f"LLM {llm.provider}/{llm.model}"
    elif llm:
        print("[i] No ANTHROPIC_API_KEY / OPENAI_API_KEY found: running the deterministic path only.", file=sys.stderr)
    print(f"Running {len(reqs)} requests - {mode}", file=sys.stderr)

    t0 = time.time()
    trace_dir = Path(a.traces)
    workers = int(os.environ.get("LLM_WORKERS", "6")) if (llm and llm.enabled) else 1

    def one(r):
        try:
            return run_case(r, llm, trace_dir)
        except Exception as e:  # never lose a row: fall back to the offline path for this case
            print(f"[!] {r['case_id']}: {e!r}; retrying offline", file=sys.stderr)
            return run_case(r, None, trace_dir)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(one, reqs))
    rows = [x[0] for x in results]
    write_csv(rows, Path(a.out))

    run_dir = CODE / "runs"
    run_dir.mkdir(exist_ok=True)
    tag = Path(a.out).stem
    meta = {"requests": len(reqs), "mode": mode, "seconds": round(time.time() - t0, 1),
            "llm_failures": getattr(llm, "failures", 0) if llm else 0,
            "validation_issues": {x[0]["case_id"]: x[1]["issues"] for x in results if x[1]["issues"]}}
    (run_dir / f"{tag}_meta.json").write_text(json.dumps(meta, indent=1))
    (run_dir / f"{tag}_usage.json").write_text(json.dumps(llm.ledger if llm else [], indent=0))
    print(json.dumps({k: meta[k] for k in ("requests", "mode", "seconds", "llm_failures")}), file=sys.stderr)
    print(f"Wrote {a.out} ({len(rows)} rows). Validation issues: {len(meta['validation_issues'])}", file=sys.stderr)


if __name__ == "__main__":
    main()
