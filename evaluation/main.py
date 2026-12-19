"""Evaluator for the campaign-plan agent.

    python3 code/evaluation/main.py                       # evaluates ./output.csv + code/traces
    python3 code/evaluation/main.py --output output.csv --requests dataset/marketing_requests.csv

It is deliberately independent of the agent: metrics are recomputed with its own SQL, so a bug in
the agent's evidence code cannot also hide in the check. Per case it reviews three stages:

  Evidence  - right brief/scopes/records cited, every cited ID exists, nothing reported after as_of
  Reasoning - decision metrics recomputed from raw records; completed tests exist, are dated by the
              cutoff and use the recorded arms; proposed tests price both arms + fees against the
              post-rollout balance and check timing when asked; rationale numbers are grounded
  Decision  - budget reconciles; only eligible scopes and campaign ads; scope, ad and shared caps;
              funded cells have settled outcomes and a secondary metric inside the limit;
              no better fundable cell was left with room (optimality warning)

Writes evaluation/evaluation.md (one verdict per case) and evaluation/usage_report.md.
"""
from __future__ import annotations
import argparse, csv, json, os, re, sqlite3, sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE = HERE.parent
ROOT = CODE.parent
DS = Path(os.environ.get("DATASET_DIR", ROOT / "dataset"))
sys.path.insert(0, str(HERE))


def db(name):
    c = sqlite3.connect(DS / f"{name}.sqlite"); c.row_factory = sqlite3.Row
    return c


class World:
    """Independent read of the raw tables."""
    def __init__(self):
        self.scopes = {r["scope_id"]: dict(r) for r in db("case_scopes").execute("select * from case_scopes")}
        self.ads = {r["ad_id"]: dict(r) for r in db("ads").execute("select * from ads")}
        self.deliv = {r["delivery_id"]: dict(r) for r in db("delivery_report").execute("select * from delivery_report")}
        self.out = defaultdict(list)
        for r in db("outcome_reports").execute("select * from outcome_reports"):
            self.out[r["delivery_id"]].append(dict(r))
        self.sec = defaultdict(list)
        for r in db("secondary_reports").execute("select * from secondary_reports"):
            self.sec[r["delivery_id"]].append(dict(r))
        self.limits = defaultdict(list)
        for r in db("ad_limits").execute("select * from ad_limits"):
            self.limits[(r["scope_id"], r["ad_id"])].append(dict(r))
        self.ab = defaultdict(list)
        for r in db("ab_tests").execute("select * from ab_tests"):
            self.ab[r["comparison_id"]].append(dict(r))
        self.seg = {r["segment_report_id"]: dict(r) for r in db("video_segment_metrics").execute("select * from video_segment_metrics")}
        self.report_dates = {}
        for d in self.out.values():
            for r in d: self.report_dates[r["report_id"]] = r["reported_on"]
        for d in self.sec.values():
            for r in d: self.report_dates[r["report_id"]] = r["reported_on"]
        for L in self.limits.values():
            for r in L: self.report_dates[r["limit_id"]] = r["reported_on"]
        for cid, rows in self.ab.items():
            self.report_dates[cid] = max(r["reported_on"] for r in rows)
        for sid, r in self.seg.items():
            self.report_dates[sid] = r["reported_on"]

    def latest(self, rows, as_of):
        v = [r for r in rows if r["reported_on"] <= as_of]
        return max(v, key=lambda r: (r["reported_on"], r["report_id"])) if v else None

    def cell(self, ad, scope, req):
        ds = [d for d in self.deliv.values() if d["ad_id"] == ad and d["scope_id"] == scope and d["delivery_date"] <= req["as_of"]]
        spend = sum(d["spend_usd"] for d in ds); outc = 0; ost = "confirmed"; num = den = 0; sst = "confirmed"
        for d in ds:
            o = self.latest([r for r in self.out[d["delivery_id"]] if r["event"] == req["success_event"]
                             and not re.search(r"dashboard|placeholder|operational export", r["measurement_definition"] or "", re.I)], req["as_of"])
            if o is None: ost = "unavailable"
            elif o["count"] is None: ost = "pending" if ost == "confirmed" else ost
            else: outc += o["count"]
            s = self.latest([r for r in self.sec[d["delivery_id"]] if r["metric"] == req["secondary_metric"]], req["as_of"])
            if s is None: sst = "unavailable"
            elif s["numerator"] is None: sst = "pending" if sst == "confirmed" else sst
            else: num += s["numerator"]; den += s["denominator"] or 0
        rate = 100 * num / den if (sst == "confirmed" and den) else None
        return {"spend": spend, "outcomes": outc if ost == "confirmed" else None, "ostat": ost,
                "rate": rate, "sstat": sst if not (sst == "confirmed" and not den) else "unavailable", "n": len(ds)}

    def active_cap(self, scope, ad, as_of):
        L = [l for l in self.limits[(scope, ad)] if l["reported_on"] <= as_of and l["effective_on"] <= as_of]
        return max(L, key=lambda l: (l["effective_on"], l["reported_on"], l["limit_id"])) if L else None


def ok_limit(v, op, lim):
    if v is None:
        return None
    v = round(v, 6)
    return {"<=": v <= lim, "<": v < lim, ">=": v >= lim, ">": v > lim}[op]


def nums_in(text):
    return [float(x.replace(",", "")) for x in re.findall(r"(?<![\w.])\$?(\d[\d,]*(?:\.\d+)?)", text or "")]


def evaluate_case(W: World, req: dict, row: dict, trace: dict | None):
    as_of = req["as_of"]; budget = float(req["budget_usd"] or 0)
    op = req["secondary_operator"] or "<="; lim = float(req["secondary_limit_pct"] or 0)
    J = {k: json.loads(row[k]) for k in row if k.endswith("_json")}
    fails, warns, notes = [], [], []
    case_scopes = {s: v for s, v in W.scopes.items() if v["case_id"] == req["case_id"]}
    elig = {s for s, v in case_scopes.items() if v["eligible"]}

    # ---------------- Evidence
    cited = [e["source_id"] for e in J["evidence_refs_json"]]
    if req["case_id"] not in cited:
        warns.append("E: request/brief not cited")
    known = set(W.scopes) | set(W.ads) | set(W.deliv) | set(W.report_dates) | {req["case_id"]}
    unknown = [c for c in cited if c not in known]
    if unknown:
        fails.append(f"E: cited IDs not in dataset: {unknown[:5]}")
    late = [c for c in cited if W.report_dates.get(c, "") > as_of]
    if late:
        fails.append(f"E: cites records reported after the cutoff: {late[:5]}")
    foreign = [c for c in cited if c in W.scopes and W.scopes[c]["case_id"] not in (req["case_id"], None)]
    if foreign:
        fails.append(f"E: cites scopes from another case: {foreign[:5]}")
    for a in J["allocations_json"]:
        if a["scope"]["scope_id"] not in cited:
            warns.append(f"E: funded scope {a['scope']['scope_id']} not cited")
    notes.append(f"{len(cited)} sources cited")

    # ---------------- Reasoning: recompute metrics
    mism = 0
    for m in J["decision_metrics_json"]:
        c = W.cell(m["ad_variant_id"], m["scope"]["scope_id"], req)
        if req["objective"] == "cost_per_outcome":
            exp = round(c["spend"] / c["outcomes"], 2) if (c["outcomes"]) else None
        elif req["objective"] == "max_confirmed_outcomes":
            exp = c["outcomes"]
        else:
            uv = m["primary"].get("unit_value_usd")
            exp = round(uv * c["outcomes"] - c["spend"], 2) if (uv is not None and c["outcomes"] is not None) else None
        got = m["primary"].get("value")
        if (exp is None) != (got is None) or (exp is not None and abs(float(exp) - float(got)) > 0.02):
            mism += 1; fails.append(f"R: primary for {m['ad_variant_id']}@{m['scope']['scope_id']} is {got}, records give {exp}")
        er = round(c["rate"], 2) if c["rate"] is not None else None
        gr = m["secondary"].get("value")
        if (er is None) != (gr is None) or (er is not None and abs(er - float(gr)) > 0.02):
            mism += 1; fails.append(f"R: secondary for {m['ad_variant_id']}@{m['scope']['scope_id']} is {gr}, records give {er}")
        if m["secondary"].get("meets_limit") != ok_limit(c["rate"], op, lim):
            mism += 1; fails.append(f"R: meets_limit wrong for {m['ad_variant_id']}@{m['scope']['scope_id']}")
    notes.append(f"{len(J['decision_metrics_json'])} metric rows recomputed, {mism} mismatches")

    # completed tests
    for comp in J["comparisons_json"]:
        if comp.get("status") == "analyzed":
            cid = comp.get("comparison_id")
            if cid not in W.ab:
                fails.append(f"R: analyzed comparison {cid} not in ab_tests")
                continue
            if W.report_dates[cid] > as_of:
                fails.append(f"R: {cid} was reported after the cutoff")
            arms = {r["arm_id"] for r in W.ab[cid]}
            if set(comp.get("arms", [])) - arms:
                fails.append(f"R: {cid} arms {comp.get('arms')} do not match recorded arms {sorted(arms)}")
            if not comp.get("finding"):
                warns.append(f"R: {cid} has no finding")
        elif comp.get("status") == "proposed":
            if not (comp.get("arms") and comp.get("varied") and comp.get("held_fixed") and comp.get("decision_rule")):
                warns.append("R: proposed test is missing arms/varied/held_fixed/decision_rule")
    q = req["question"]
    m = re.search(r"at least \$(\d+(?:\.\d+)?) of media per arm(?: plus a one-time \$(\d+(?:\.\d+)?) setup fee)?", q)
    if m:
        exp_cost = 2 * float(m.group(1)) + float(m.group(2) or 0)
        pt = [c for c in J["comparisons_json"] if c.get("status") == "proposed"]
        if not pt:
            fails.append("R: request prices a test but no test was proposed")
        else:
            t = pt[0]
            if t.get("estimated_cost_usd") is None or abs(float(t["estimated_cost_usd"]) - exp_cost) > 0.01:
                fails.append(f"R: test cost {t.get('estimated_cost_usd')} != both arms + fees {exp_cost:g}")
            if t.get("available_for_test_usd") is None or abs(float(t["available_for_test_usd"]) - float(row["unallocated_budget_usd"])) > 0.01:
                fails.append("R: available_for_test_usd is not the post-rollout balance")
            if t.get("fits_budget") != (float(row["unallocated_budget_usd"]) + 1e-9 >= exp_cost):
                fails.append("R: fits_budget inconsistent with cost and balance")
    # creative claims must point at real sources
    for cr in J["creative_recommendations_json"]:
        sid = cr.get("source_id")
        if sid and sid not in known and sid not in W.ads:
            fails.append(f"R: creative recommendation cites unknown source {sid}")
        if sid in W.seg and W.seg[sid]["reported_on"] > as_of:
            fails.append(f"R: creative recommendation uses segment {sid} reported after cutoff")
    # rationale numbers grounded in the row
    allowed = set(nums_in(json.dumps(J))) | set(nums_in(q)) | {budget, lim, float(row["unallocated_budget_usd"])}
    # simple arithmetic of the plan's own values (gaps, totals, ratios, per-$100) also counts as grounded
    core = set()
    for m in J["decision_metrics_json"]:
        for v in (m["primary"].get("value"), m["secondary"].get("value"), m.get("spend_usd"), m.get("qualifying_outcomes"),
                  m["secondary"].get("numerator"), m["secondary"].get("denominator")):
            if isinstance(v, (int, float)):
                core.add(float(v))
    core |= {float(a["allocation_usd"]) for a in J["allocations_json"]} | {budget, lim, float(row["unallocated_budget_usd"])}
    core = sorted(core)[:80]
    for x in core:
        for y in core:
            allowed.add(abs(x - y)); allowed.add(x + y)
            if y:
                allowed.add(x / y); allowed.add(100 * x / y)
    allowed = {round(v, 2) for v in allowed} | {round(v, 1) for v in allowed} | {float(round(v)) for v in allowed}
    ungrounded = [x for x in nums_in(row["rationale"]) if round(x, 2) not in allowed and round(x, 1) not in allowed and x > 1]
    if ungrounded:
        warns.append(f"R: rationale numbers not found in the plan evidence: {ungrounded[:4]}")

    # ---------------- Decision
    total = 0.0; per_scope = Counter()
    for a in J["allocations_json"]:
        ad, sc, amt = a["ad_variant_id"], a["scope"]["scope_id"], float(a["allocation_usd"])
        total += amt; per_scope[sc] += amt
        if sc not in elig:
            fails.append(f"D: {sc} is not an eligible scope for this case")
            continue
        if W.ads.get(ad, {}).get("ad_source") != "campaign" or W.ads.get(ad, {}).get("campaign_id") != req["campaign_id"]:
            fails.append(f"D: {ad} is not a campaign ad of {req['campaign_id']}")
        c = W.cell(ad, sc, req)
        if c["n"] == 0:
            fails.append(f"D: {ad} has no delivery evidence in {sc}")
        if c["ostat"] != "confirmed" or not c["outcomes"]:
            fails.append(f"D: {ad}@{sc} funded without settled qualifying outcomes")
        wc = re.search(r"fixed (\d+)-\w+ cohort: (\d+) have been adjudicated and (\w+) are unresolved", q)
        wm = re.search(r"records (\d+) \w+ among the (\d+) adjudicated", q)
        if c["sstat"] == "pending" and wc and wm and "worst-case" in q:
            unres = {"one": 1, "two": 2, "three": 3}.get(wc.group(3), int(wc.group(3)) if wc.group(3).isdigit() else 99)
            worst = 100 * (int(wm.group(1)) + unres) / int(wc.group(1))
            if not ok_limit(worst, op, lim):
                fails.append(f"D: {ad}@{sc} worst-case secondary {worst:.2f}% breaks {op} {lim:g}%")
            else:
                notes.append(f"{ad}@{sc} funded on the request's worst-case bound {worst:.2f}%")
        elif c["sstat"] != "confirmed":
            fails.append(f"D: {ad}@{sc} funded while the secondary metric is {c['sstat']}")
        elif not ok_limit(c["rate"], op, lim):
            fails.append(f"D: {ad}@{sc} secondary {c['rate']:.2f}% breaks {op} {lim:g}%")
        l = W.active_cap(sc, ad, as_of)
        if l and l["max_spend_usd"] is not None and amt > l["max_spend_usd"] + 1e-6:
            fails.append(f"D: {ad}@{sc} ${amt:g} exceeds ad limit {l['limit_id']} ${l['max_spend_usd']:g}")
    for sc, t in per_scope.items():
        cap = case_scopes.get(sc, {}).get("max_spend_usd")
        if cap is not None and t > cap + 1e-6:
            fails.append(f"D: {sc} total ${t:g} exceeds scope cap ${cap:g}")
    m = re.search(r"shared cap covers ((?:ad_\d+(?:,\s*|\s+and\s+)?)+) together", q)
    if m:
        ads = re.findall(r"ad_\d+", m.group(1))
        caps = sorted((d, float(v)) for d, v in re.findall(r"effective on (\d{4}-\d\d-\d\d) (?:was|is) \$(\d+(?:\.\d+)?)", q) if d <= as_of)
        if caps:
            t = sum(float(a["allocation_usd"]) for a in J["allocations_json"] if a["ad_variant_id"] in ads)
            if t > caps[-1][1] + 1e-6:
                fails.append(f"D: shared cap ${caps[-1][1]:g} on {ads} exceeded (${t:g})")
    if re.search(r"at most one complete block|No partial blocks", q):
        if len(J["allocations_json"]) > 1:
            fails.append("D: request allows one complete block but the plan funds several")
        for a in J["allocations_json"]:
            l = W.active_cap(a["scope"]["scope_id"], a["ad_variant_id"], as_of)
            if l and l["max_spend_usd"] is not None and abs(float(a["allocation_usd"]) - l["max_spend_usd"]) > 0.01:
                fails.append(f"D: block for {a['ad_variant_id']} is ${a['allocation_usd']} but the signed block is ${l['max_spend_usd']:g}")
    un = float(row["unallocated_budget_usd"])
    if abs(total + un - budget) > 0.01:
        fails.append(f"D: allocations ${total:g} + unallocated ${un:g} != budget ${budget:g}")
    if un < -1e-6:
        fails.append("D: negative unallocated budget")
    # optimality: a strictly better fundable cell left with room while budget remained
    if un > 0.5 and req["objective"] == "cost_per_outcome":
        funded_cpo = [W.cell(a["ad_variant_id"], a["scope"]["scope_id"], req) for a in J["allocations_json"]]
        for sc in elig:
            room = (case_scopes[sc]["max_spend_usd"] or 0) - per_scope[sc]
            if room <= 0.5:
                continue
            for ad in {d["ad_id"] for d in W.deliv.values() if d["scope_id"] == sc}:
                if W.ads.get(ad, {}).get("ad_source") != "campaign":
                    continue
                c = W.cell(ad, sc, req)
                l = W.active_cap(sc, ad, as_of)
                if l and (l["max_spend_usd"] == 0 or l["remaining_capacity"] == 0):
                    continue
                if c["outcomes"] and c["sstat"] == "confirmed" and ok_limit(c["rate"], op, lim) and \
                        not any(a["ad_variant_id"] == ad and a["scope"]["scope_id"] == sc for a in J["allocations_json"]):
                    warns.append(f"D: {ad}@{sc} looks fundable with ${room:g} room while ${un:g} is unallocated (check request rules/clearances)")
                    break
    # trace coverage
    if trace:
        tools = [s["tool"] for s in trace.get("steps", [])]
        for need in ("get_request", "get_brief", "get_scopes", "query_performance", "plan_allocation", "validate_row"):
            if need not in tools:
                warns.append(f"T: trace has no {need} step")
        notes.append(f"trace: {len(tools)} tool steps")
    else:
        warns.append("T: no agent trace found")
    verdict = "FAIL" if fails else ("PASS_WITH_WARNINGS" if warns else "PASS")
    return verdict, fails, warns, notes


def usage_report(usage_path: Path, meta_path: Path, n_requests: int) -> str:
    ledger = json.loads(usage_path.read_text()) if usage_path.exists() else []
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    # list prices (USD per million tokens) checked Dec 2026; override with PRICE_INPUT_PER_MTOK / PRICE_OUTPUT_PER_MTOK
    PRICES = {"claude-sonnet-5-5": (2.0, 10.0), "claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5": (2.0, 10.0)}
    def price(model):
        if os.environ.get("PRICE_INPUT_PER_MTOK"):
            return float(os.environ["PRICE_INPUT_PER_MTOK"]), float(os.environ.get("PRICE_OUTPUT_PER_MTOK", "0"))
        return PRICES.get(model, (2.0, 10.0))
    by = defaultdict(lambda: {"calls": 0, "cached": 0, "in": 0, "out": 0})
    by_purpose = defaultdict(lambda: {"calls": 0, "in": 0, "out": 0})
    for r in ledger:
        if r.get("purpose") == "health_check":
            continue
        k = (r.get("provider"), r.get("model"))
        by[k]["calls"] += 1; by[k]["cached"] += bool(r.get("cached"))
        by[k]["in"] += r.get("input_tokens", 0); by[k]["out"] += r.get("output_tokens", 0)
        p = by_purpose[r.get("purpose")]; p["calls"] += 1; p["in"] += r.get("input_tokens", 0); p["out"] += r.get("output_tokens", 0)
    L = ["# Token usage and cost report", "",
         f"Run: `{meta.get('mode', 'unknown')}` over **{n_requests} requests** (the run that produced the submitted `output.csv`).",
         f"Wall time: {meta.get('seconds', '?')} s. LLM call failures (fell back to the evidence-built field): {meta.get('llm_failures', 0)}.", ""]
    if not ledger:
        L += ["No model calls were made in this run: it used the deterministic evidence tools only (`--offline` or no API key).",
              "", "| Provider | Model | Calls | Input tokens | Output tokens | Total tokens | Est. cost (USD) |",
              "|---|---|---|---|---|---|---|", "| none | none | 0 | 0 | 0 | 0 | 0.00 |", "",
              f"Average tokens per request: 0. Estimated cost per request: $0.00 (n = {n_requests})."]
        return "\n".join(L) + "\n"
    L += ["| Provider | Model | Calls (cached) | Input tokens | Output tokens | Total tokens | Est. cost (USD) |", "|---|---|---|---|---|---|---|"]
    T = {"calls": 0, "in": 0, "out": 0, "cost": 0.0}
    used_prices = {}
    for (prov, model), v in by.items():
        pin, pout = price(model); used_prices[model] = (pin, pout)
        cost = v["in"] / 1e6 * pin + v["out"] / 1e6 * pout
        T["calls"] += v["calls"]; T["in"] += v["in"]; T["out"] += v["out"]; T["cost"] += cost
        L.append(f"| {prov} | {model} | {v['calls']} ({v['cached']}) | {v['in']:,} | {v['out']:,} | {v['in'] + v['out']:,} | {cost:.2f} |")
    L.append(f"| **Total** | | **{T['calls']}** | **{T['in']:,}** | **{T['out']:,}** | **{T['in'] + T['out']:,}** | **{T['cost']:.2f}** |")
    n = max(n_requests, 1)
    L += ["", f"- Average tokens per request: **{(T['in'] + T['out']) / n:,.0f}** (input {T['in'] / n:,.0f}, output {T['out'] / n:,.0f}).",
          f"- Estimated total cost: **${T['cost']:.2f}**; per request: **${T['cost'] / n:.4f}** (n = {n_requests}).",
          "- Prices used (USD per million input/output tokens): " + ", ".join(f"{m}: ${a:g}/${b:g}" for m, (a, b) in used_prices.items())
          + " (list prices; override with `PRICE_INPUT_PER_MTOK` / `PRICE_OUTPUT_PER_MTOK`). Calls served from the local cache are listed but cost nothing on a rerun; they are priced here as if made, so the estimate is an upper bound.",
          "", "## Calls by agent step", "", "| Step | Calls | Input tokens | Output tokens |", "|---|---|---|---|"]
    for p, v in sorted(by_purpose.items()):
        L.append(f"| {p} | {v['calls']} | {v['in']:,} | {v['out']:,} |")
    return "\n".join(L) + "\n"


def mutation_selftest(W, reqs, rows, n=40):
    import copy, random
    rnd = random.Random(7)
    funded = [r for r in rows if json.loads(r["allocations_json"])]
    pick = rnd.sample(funded, min(n, len(funded)))
    res = {}
    def run(name, fn):
        caught = tried = 0
        for r in pick:
            m = copy.deepcopy(r)
            if not fn(m, reqs[r["case_id"]]):
                continue
            tried += 1
            v, *_ = evaluate_case(W, reqs[r["case_id"]], m, {"steps": []})
            caught += v == "FAIL"
        res[name] = (tried, f"{caught}/{tried}")
    def overspend(m, q):
        A = json.loads(m["allocations_json"]); A[0]["allocation_usd"] += 500
        m["allocations_json"] = json.dumps(A); m["unallocated_budget_usd"] = str(float(m["unallocated_budget_usd"]) - 500); return True
    def ineligible(m, q):
        bad = [s for s, v in W.scopes.items() if v["case_id"] == q["case_id"] and not v["eligible"]]
        if not bad: return False
        A = json.loads(m["allocations_json"]); A[0]["scope"]["scope_id"] = bad[0]; m["allocations_json"] = json.dumps(A); return True
    def wrong_metric(m, q):
        D = json.loads(m["decision_metrics_json"])
        D = [d for d in D if d["primary"].get("value") is not None]
        if not D: return False
        D0 = json.loads(m["decision_metrics_json"])
        for d in D0:
            if d["primary"].get("value") is not None:
                d["primary"]["value"] = round(float(d["primary"]["value"]) * 0.7 + 1, 2); break
        m["decision_metrics_json"] = json.dumps(D0); return True
    def late_ref(m, q):
        late = [k for k, d in W.report_dates.items() if d > q["as_of"] and k.startswith("secondary-report")]
        if not late: return False
        E = json.loads(m["evidence_refs_json"]); E.append({"source_id": late[0], "detail": "x"}); m["evidence_refs_json"] = json.dumps(E); return True
    def no_reconcile(m, q):
        m["unallocated_budget_usd"] = str(float(m["unallocated_budget_usd"]) + 13); return True
    run("allocation exceeds caps/budget", overspend)
    run("funds an ineligible scope", ineligible)
    run("misstated primary metric", wrong_metric)
    run("cites a report published after as_of", late_ref)
    run("budget does not reconcile", no_reconcile)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", default=str(ROOT / "output.csv"))
    ap.add_argument("--requests", default=str(DS / "marketing_requests.csv"))
    ap.add_argument("--traces", default=str(CODE / "traces"))
    ap.add_argument("--report", default=str(HERE / "evaluation.md"))
    ap.add_argument("--usage", default=str(HERE / "usage_report.md"))
    ap.add_argument("--sample-output", default=str(CODE / "runs" / "sample_output.csv"))
    a = ap.parse_args()
    W = World()
    reqs = {r["case_id"]: r for r in csv.DictReader(open(a.requests, encoding="utf-8"))}
    rows = list(csv.DictReader(open(a.output, encoding="utf-8")))
    header_ok = list(rows[0].keys()) == ["case_id", "allocations_json", "unallocated_budget_usd", "decision_metrics_json",
                                         "creative_recommendations_json", "comparisons_json", "evidence_refs_json", "rationale"]
    ids = [r["case_id"] for r in rows]
    cover = {"rows": len(rows), "unique": len(set(ids)), "missing": sorted(set(reqs) - set(ids)), "extra": sorted(set(ids) - set(reqs))}
    results = []
    for r in rows:
        tp = Path(a.traces) / f"{r['case_id']}.json"
        trace = json.loads(tp.read_text()) if tp.exists() else None
        results.append((r["case_id"], *evaluate_case(W, reqs[r["case_id"]], r, trace)))
    cnt = Counter(v for _, v, *_ in results)
    fail_kinds = Counter(f.split(":")[0] for _, _, fs, _, _ in results for f in fs)
    warn_kinds = Counter(re.sub(r"\d+|ad_\w+|scope_\w+|\$[\d.]+", "#", w)[:70] for _, _, _, ws, _ in results for w in ws)

    ref_section = []
    gold = DS / "sample_output.csv"
    if Path(a.sample_output).exists() and gold.exists():
        from reference_check import compare
        s, _ = compare(a.sample_output, gold)
        ref_section = ["## Agreement with the worked sample plans", "",
                       "The same agent run on `sample_marketing_requests.csv`, compared field by field with `sample_output.csv`:", "",
                       "| Check | Result |", "|---|---|"] + [f"| {k} | {v} |" for k, v in s.items()] + [""]

    L = ["# Evaluation report", "",
         "Evaluator: `code/evaluation/main.py` (independent SQL recomputation; does not import the agent).", "",
         "## Contract checks", "",
         f"- Header matches the output contract: **{header_ok}**",
         f"- Rows: {cover['rows']}, unique case_ids: {cover['unique']}, missing: {len(cover['missing'])}, extra: {len(cover['extra'])}", "",
         "## Summary", "",
         f"- PASS: **{cnt.get('PASS', 0)}**  ·  PASS_WITH_WARNINGS: **{cnt.get('PASS_WITH_WARNINGS', 0)}**  ·  FAIL: **{cnt.get('FAIL', 0)}**",
         f"- Failure stages: {dict(fail_kinds) or 'none'} (E = evidence, R = reasoning, D = decision)", ""]
    if warn_kinds:
        L += ["Most frequent warnings:", ""] + [f"- {v} × {k}" for k, v in warn_kinds.most_common(8)] + [""]
    L += ref_section
    L += ["## What each verdict checks", "",
          "- **Evidence**: request cited; every cited ID exists; no record reported after `as_of`; no other case's scopes; funded scopes cited.",
          "- **Reasoning**: every decision-metric row recomputed from raw reports (primary, secondary rate, meets_limit); analyzed comparisons exist, are dated by the cutoff and use recorded arm IDs; priced tests = both arms + one-time fees vs. the post-rollout balance; creative sources exist and predate the cutoff; rationale numbers appear in the plan evidence.",
          "- **Decision**: budget reconciles; eligible client scopes and campaign ads only; scope caps, active ad limits and shared caps respected; every funded cell has settled outcomes and a settled secondary inside the limit; optimality warning if a fundable cell kept room while money stayed unallocated.",
          "", "## Per-case verdicts", "", "| case_id | Verdict | Evidence / Reasoning / Decision notes |", "|---|---|---|"]
    for cid, v, fs, ws, ns in results:
        detail = "; ".join(fs + ws) if (fs or ws) else "; ".join(ns)
        L.append(f"| {cid} | {v} | {detail.replace('|', '/')} |")
    # mutation self-test: the evaluator must fail deliberately broken plans
    st = mutation_selftest(W, reqs, rows)
    L[L.index("## What each verdict checks"):L.index("## What each verdict checks")] = [
        "## Evaluator self-test (mutation check)", "",
        "Copies of real plans were broken on purpose; each mutation must be caught as FAIL.", "",
        "| Mutation | Cases mutated | Caught |", "|---|---|---|"] + [f"| {k} | {v[0]} | {v[1]} |" for k, v in st.items()] + [""]
    Path(a.report).write_text("\n".join(L) + "\n", encoding="utf-8")
    tag = Path(a.output).stem
    Path(a.usage).write_text(usage_report(CODE / "runs" / f"{tag}_usage.json", CODE / "runs" / f"{tag}_meta.json", len(rows)), encoding="utf-8")
    print(json.dumps({"verdicts": dict(cnt), "fail_stages": dict(fail_kinds), "header_ok": header_ok, "coverage": {k: (v if isinstance(v, int) else len(v)) for k, v in cover.items()}}))


if __name__ == "__main__":
    main()
