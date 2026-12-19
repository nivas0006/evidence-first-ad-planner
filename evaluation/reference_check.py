"""Compares a generated output CSV with the worked sample plans (dataset/sample_output.csv).

Used during development to calibrate the agent and reported in evaluation.md as the
reference-agreement section. Scores per column, so regressions show where they happen."""
from __future__ import annotations
import csv, json, sys
from pathlib import Path


def load(p):
    return {r["case_id"]: r for r in csv.DictReader(open(p, encoding="utf-8"))}


def norm_alloc(L):
    return sorted((x["ad_variant_id"], x["scope"]["scope_id"], round(float(x["allocation_usd"]), 2)) for x in L)


def compare(mine_path, gold_path):
    mine, gold = load(mine_path), load(gold_path)
    agg = {"alloc_exact": 0, "unalloc_exact": 0, "metric_pairs": 0, "metric_primary_ok": 0,
           "metric_secondary_ok": 0, "metric_limit_ok": 0, "ref_recall_sum": 0.0,
           "analyzed_recall_hits": 0, "analyzed_total": 0, "proposed_hit": 0, "proposed_total": 0,
           "creative_hit": 0, "creative_total": 0, "cases": 0}
    per = []
    for cid, g in gold.items():
        m = mine.get(cid)
        if not m:
            continue
        agg["cases"] += 1
        ga, ma = json.loads(g["allocations_json"]), json.loads(m["allocations_json"])
        a_ok = norm_alloc(ga) == norm_alloc(ma)
        u_ok = abs(float(g["unallocated_budget_usd"]) - float(m["unallocated_budget_usd"])) < 0.01
        agg["alloc_exact"] += a_ok; agg["unalloc_exact"] += u_ok
        gm = {(x["ad_variant_id"], x["scope"]["scope_id"]): x for x in json.loads(g["decision_metrics_json"])}
        mm = {(x["ad_variant_id"], x["scope"]["scope_id"]): x for x in json.loads(m["decision_metrics_json"])}
        for k, gx in gm.items():
            agg["metric_pairs"] += 1
            mx = mm.get(k)
            if not mx:
                continue
            gp, mp = gx["primary"].get("value"), mx["primary"].get("value")
            agg["metric_primary_ok"] += (gp is None and mp is None) or (gp is not None and mp is not None and abs(float(gp) - float(mp)) < 0.02)
            gs, ms = gx["secondary"].get("value"), mx["secondary"].get("value")
            agg["metric_secondary_ok"] += (gs is None and ms is None) or (gs is not None and ms is not None and abs(float(gs) - float(ms)) < 0.02)
            agg["metric_limit_ok"] += gx["secondary"].get("meets_limit") == mx["secondary"].get("meets_limit")
        gr = {x["source_id"] for x in json.loads(g["evidence_refs_json"])}
        mr = {x["source_id"] for x in json.loads(m["evidence_refs_json"])}
        rec = len(gr & mr) / len(gr) if gr else 1.0
        agg["ref_recall_sum"] += rec
        gc = json.loads(g["comparisons_json"]); mc = json.loads(m["comparisons_json"])
        g_an = {c["comparison_id"] for c in gc if c.get("status") == "analyzed"}
        m_an = {c["comparison_id"] for c in mc if c.get("status") == "analyzed"}
        agg["analyzed_total"] += len(g_an); agg["analyzed_recall_hits"] += len(g_an & m_an)
        if any(c.get("status") == "proposed" for c in gc):
            agg["proposed_total"] += 1
            agg["proposed_hit"] += any(c.get("status") == "proposed" for c in mc)
        if json.loads(g["creative_recommendations_json"]):
            agg["creative_total"] += 1
            agg["creative_hit"] += bool(json.loads(m["creative_recommendations_json"]))
        per.append({"case_id": cid, "alloc": a_ok, "unalloc": u_ok, "ref_recall": round(rec, 2),
                    "missing_refs": sorted(gr - mr), "analyzed_missing": sorted(g_an - m_an),
                    "extra_analyzed": sorted(m_an - g_an)})
    n = agg["cases"] or 1
    summary = {
        "cases": agg["cases"],
        "allocation_exact": f"{agg['alloc_exact']}/{n}",
        "unallocated_exact": f"{agg['unalloc_exact']}/{n}",
        "metric_primary_match": f"{agg['metric_primary_ok']}/{agg['metric_pairs']}",
        "metric_secondary_match": f"{agg['metric_secondary_ok']}/{agg['metric_pairs']}",
        "meets_limit_match": f"{agg['metric_limit_ok']}/{agg['metric_pairs']}",
        "evidence_ref_recall": round(agg["ref_recall_sum"] / n, 3),
        "analyzed_comparison_recall": f"{agg['analyzed_recall_hits']}/{agg['analyzed_total']}",
        "proposed_test_recall": f"{agg['proposed_hit']}/{agg['proposed_total']}",
        "creative_rec_recall": f"{agg['creative_hit']}/{agg['creative_total']}",
    }
    return summary, per


if __name__ == "__main__":
    s, per = compare(sys.argv[1], sys.argv[2])
    print(json.dumps(s, indent=1))
    if "-v" in sys.argv:
        for p in per:
            if not (p["alloc"] and p["ref_recall"] >= 0.99 and not p["analyzed_missing"]):
                print(p)
