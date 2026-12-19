"""Turns verified evidence into the eight output columns.

Everything numeric here is computed from records. The LLM layer (agent.py) may rewrite the
prose fields (`finding`, `decision_rule`, `proposed_change`, `reason`, `rationale`, details),
but `validate_row` re-checks IDs, budget arithmetic and limits before anything is written."""
from __future__ import annotations
import re
from datetime import date, timedelta
from . import data
from .evidence import Request, Cell, passes, video_segments, ab_tests_for, delivery_outcome, delivery_secondary
from .planner import Constraints, Candidate, score, unit_value, _clean

UNITS = {"cost_per_outcome": "USD", "net_value": "USD", "max_confirmed_outcomes": "count"}


def r2(x):
    return None if x is None else round(float(x), 2)


def human(event: str) -> str:
    return event.replace("_", " ")


def fdate(d: str) -> str:
    try:
        return date.fromisoformat(d).strftime("%b %-d")
    except Exception:
        return d


def mmss(ms: int) -> str:
    s = int(ms // 1000)
    frac = ms % 1000
    base = f"{s // 60:02d}:{s % 60:02d}"
    return base + (f".{frac:03d}".rstrip("0") if frac else "")


# --------------------------------------------------------------- metrics ----
def primary_value(req: Request, cons: Constraints, c: Cell):
    if c.outcome_status != "confirmed" or c.outcomes is None:
        return None, c.outcome_status
    if req.objective == "max_confirmed_outcomes":
        return c.outcomes, "confirmed"
    if req.objective == "net_value":
        v = unit_value(req, cons, c.ad_id)
        if v is None:
            return None, "unavailable"
        return r2(v * c.outcomes - c.spend), "confirmed"
    if not c.outcomes:
        return None, "unavailable"
    return r2(c.spend / c.outcomes), "confirmed"


def metric_entry(req: Request, cons: Constraints, cand: Candidate) -> dict:
    c = cand.cell
    pv, ps = primary_value(req, cons, c)
    sv = r2(c.sec_rate)
    sec = {"name": req.secondary_metric, "unit": "percent", "value": sv,
           "numerator": c.sec_num if c.sec_status == "confirmed" else None,
           "denominator": c.sec_den if c.sec_den else None,
           "status": c.sec_status if c.sec_status != "confirmed" else "confirmed",
           "operator": req.operator, "limit": _clean(req.limit),
           "meets_limit": passes(sv, req.operator, req.limit) if c.sec_status == "confirmed" else None}
    if c.sec_status == "pending" and c.sec_settles_on:
        sec["expected_on"] = c.sec_settles_on
    if c.worst_case:
        sec.update({"status": "pending", "value": None, "best_case_pct": c.worst_case["best_pct"],
                    "worst_case_pct": c.worst_case["worst_pct"],
                    "tolerable_additional_events": c.worst_case["tolerable_additional"],
                    "meets_limit_worst_case": passes(c.worst_case["worst_pct"], req.operator, req.limit)})
    out = {"ad_variant_id": c.ad_id, "scope": {"scope_id": c.scope_id},
           "spend_usd": _clean(c.spend), "qualifying_outcomes": c.outcomes,
           "primary": {"name": req.objective, "unit": UNITS.get(req.objective, "USD"), "value": pv, "status": ps},
           "secondary": sec}
    if req.objective == "net_value":
        uv = unit_value(req, cons, c.ad_id)
        out["primary"]["unit_value_usd"] = uv
        out["primary"]["net_value_per_dollar"] = r2((uv * c.outcomes - c.spend) / c.spend) if (uv is not None and c.outcomes is not None and c.spend) else None
    if c.zero_review:
        out["separate_review"] = {"name": c.zero_review["metric"], "numerator": c.zero_review["numerator"],
                                  "denominator": c.zero_review["denominator"] or None, "status": c.zero_review["status"],
                                  "requirement": "zero", "meets_requirement": (c.zero_review["numerator"] == 0) if c.zero_review["status"] == "confirmed" else None,
                                  "source_ids": c.zero_review["refs"]}
    if cons.reservation_mode:
        from .planner import reservation_projection
        rp = reservation_projection(req, cons, cand)
        if rp:
            out["reservation_projection"] = rp
    if cons.single_block:
        from .planner import block_projection
        blk, proj = block_projection(cand)
        if blk is not None:
            out["block_projection"] = {"signed_block_usd": _clean(blk), "historical_spend_usd": _clean(c.spend),
                                       "historical_outcomes": c.outcomes, "projected_outcomes": proj,
                                       "method": "floor(block / historical spend x historical outcomes)",
                                       "status": "projected", "source_id": cand.limit_row["limit_id"]}
    if req.objective == "cost_per_outcome" and c.outcomes is not None and c.spend:
        out["primary"]["outcomes_per_100_usd"] = r2(100 * c.outcomes / c.spend)
    return out


# ------------------------------------------------------------ A/B tests -----
def _held_fixed(text: str) -> list[str]:
    m = re.search(r"Both arms shared (.+?)\.", text)
    if not m:
        return []
    parts = re.split(r",\s*(?:and\s+)?|\s+and\s+", m.group(1))
    return [p.strip() for p in parts if p.strip()]


def _varied(text: str) -> str:
    if "Use the ad catalog" in text:
        return text.split(". ")[0].strip().rstrip(".") + " (verified against the ad catalog below)."
    t = text.split("Arm B contains the change.")[-1].strip()
    sents = re.split(r"(?<=\.)\s+", t)
    return sents[-1].strip() if sents else t


CONTAMINATION = re.compile(r"refill delivery|scope recorded separately|never used the .*roster|cannot clear household overlap|"
                           r"open countertop|unlinked roster|do not share the first-install", re.I)


def _ad_diff(a: dict, b: dict) -> list[str]:
    out = []
    if (a.get("ad_copy") or "").strip() != (b.get("ad_copy") or "").strip():
        out.append("ad copy")
    if (a.get("cta") or "") != (b.get("cta") or ""):
        out.append(f"CTA label ({a.get('cta')} vs {b.get('cta')})")
    if (a.get("media_path") or "") != (b.get("media_path") or ""):
        fa = (a.get("media_path") or "text only").split("/")[-1]
        fb = (b.get("media_path") or "text only").split("/")[-1]
        out.append(f"media ({fa} vs {fb})")
    return out


def analyze_test(comparison_id: str, rows: list[dict], req: Request, cons: Constraints) -> dict:
    arms: dict[str, list] = {}
    for r in sorted(rows, key=lambda r: (r["arm_id"], r["delivery_id"])):
        arms.setdefault(r["arm_id"], []).append(r)
    deliveries = {d["delivery_id"]: d for d in data.table("delivery_report")}
    ads_by_id = {a["ad_id"]: a for a in data.table("ads")}
    # the assigned panel = the scope of the control arm's first delivery
    first_arm = sorted(arms)[0]
    panel_scope = deliveries.get(arms[first_arm][0]["delivery_id"], {}).get("scope_id")
    arm_results, refs, excluded = [], [], []
    for arm_id, rs in arms.items():
        spend = 0.0; outc = 0; ostat = "confirmed"; num = 0; den = 0; sstat = "confirmed"
        dids, ad_ids = [], []
        for r in rs:
            d = deliveries.get(r["delivery_id"])
            if not d:
                continue
            contaminated = (len(rs) > 1 and (CONTAMINATION.search(r["assignment_method"].split(".")[0] + ".") is not None
                                             or (panel_scope and d["scope_id"] != panel_scope)))
            if contaminated:
                excluded.append({"arm_id": arm_id, "delivery_id": d["delivery_id"], "scope_id": d["scope_id"],
                                 "reason": r["assignment_method"].split(". ")[0] + ": recorded outside the assigned panel, so it is not pooled"})
                refs.append((d["delivery_id"], f"{arm_id} refill/extra delivery in {d['scope_id']} excluded from the pooled arm result (outside the assignment roster)."))
                continue
            dids.append(d["delivery_id"])
            if d["ad_id"] not in ad_ids:
                ad_ids.append(d["ad_id"])
            spend += d["spend_usd"]
            o, _ = delivery_outcome(d["delivery_id"], req.success_event, req.as_of)
            if o is None:
                ostat = "unavailable"
            elif o["count"] is None:
                ostat = "pending" if ostat == "confirmed" else ostat
                refs.append((o["report_id"], f"{arm_id} qualifying outcomes pending; expected {o['settles_on']}"))
            else:
                outc += o["count"]
                refs.append((o["report_id"], f"{arm_id} ({d['ad_id']}, {d['delivery_id']}): {o['count']} {human(req.success_event)} on ${d['spend_usd']:g}"))
            s, _ = delivery_secondary(d["delivery_id"], req.secondary_metric, req.as_of)
            if s is None:
                sstat = "unavailable"
            elif s["numerator"] is None:
                sstat = "pending" if sstat == "confirmed" else sstat
                refs.append((s["report_id"], f"{arm_id} {human(req.secondary_metric)} pending; expected {s['settles_on']}"))
            else:
                num += s["numerator"]; den += s["denominator"] or 0
                refs.append((s["report_id"], f"{arm_id} {human(req.secondary_metric)}: {s['numerator']} of {s['denominator']} over {s['window_days']} days"))
        cpo = r2(spend / outc) if (ostat == "confirmed" and outc) else None
        rate = r2(100 * num / den) if (sstat == "confirmed" and den) else None
        arm_results.append({"arm_id": arm_id, "ad_ids": ad_ids, "delivery_ids": dids,
                            "spend_usd": _clean(spend), "qualifying_outcomes": outc if ostat == "confirmed" else None,
                            "outcome_status": ostat, "cost_per_outcome": cpo,
                            "secondary_numerator": num if sstat == "confirmed" else None,
                            "secondary_denominator": den or None, "secondary_rate_pct": rate,
                            "secondary_status": sstat,
                            "meets_limit": passes(rate, req.operator, req.limit) if rate is not None else None})
    treat = next((r for r in rows if "treatment" in r["changed_element"].lower() or r["arm_id"] != first_arm), rows[-1])
    recorded = _varied(treat["changed_element"])
    held = _held_fixed(next((r["held_fixed"] for r in rows if r["held_fixed"]), ""))
    # verify the change against the catalog: what actually differs between the arms' ads
    actual = []
    if len(arm_results) >= 2 and arm_results[0]["ad_ids"] and arm_results[1]["ad_ids"]:
        a0 = ads_by_id.get(arm_results[0]["ad_ids"][0], {}); a1 = ads_by_id.get(arm_results[1]["ad_ids"][0], {})
        actual = _ad_diff(a0, a1)
    varied = [recorded] + [f"catalog check: {d}" for d in actual if not (d == "ad copy" and "cop" in recorded.lower() or "caption" in recorded.lower() or "line" in recorded.lower())]
    reported = max(r["reported_on"] for r in rows)
    random_assign = bool(re.search(r"random", " ".join(r["assignment_method"] for r in rows), re.I))
    isolates = random_assign and not excluded and len(actual) <= 1 and "CTA difference" not in " ".join(r["changed_element"] for r in rows)
    finding = finding_text(arm_results, req, recorded, excluded, actual, isolates)
    out = {"status": "analyzed", "comparison_id": comparison_id,
           "arms": [a["arm_id"] for a in arm_results], "varied": varied, "held_fixed": held,
           "arm_results": arm_results, "reported_on": reported,
           "isolates_single_element": isolates, "finding": finding}
    if excluded:
        out["excluded_deliveries"] = excluded
    return out, refs


def finding_text(arms: list[dict], req: Request, varied: str, excluded=None, actual=None, isolates=True) -> str:
    bits = []
    for a in arms:
        ads = "/".join(a["ad_ids"])
        if a["cost_per_outcome"] is not None:
            p = f"${a['cost_per_outcome']:g} per outcome ({a['qualifying_outcomes']} on ${a['spend_usd']:g})"
        elif a["outcome_status"] != "confirmed":
            p = f"outcomes {a['outcome_status']}"
        else:
            p = f"{a['qualifying_outcomes']} outcomes on ${a['spend_usd']:g}"
        if a["secondary_rate_pct"] is not None:
            s = f"{a['secondary_rate_pct']:g}% {human(req.secondary_metric)} ({a['secondary_numerator']}/{a['secondary_denominator']}), {'meets' if a['meets_limit'] else 'misses'} the {req.operator} {req.limit:g}% limit"
        else:
            s = f"{human(req.secondary_metric)} {a['secondary_status']}"
        bits.append(f"{a['arm_id']} ({ads}): {p}; {s}")
    winner = None
    ok = [a for a in arms if a["meets_limit"] and a["cost_per_outcome"] is not None]
    if ok:
        winner = min(ok, key=lambda a: a["cost_per_outcome"])
    tail = (f" Within the limit, {winner['arm_id']} is the better arm on cost per outcome." if winner
            else " No arm both settled and met the secondary limit, so the test cannot pick a winner yet.")
    if excluded:
        tail += (" " + ", ".join(e["delivery_id"] for e in excluded) +
                 " ran under the treatment label outside the assigned panel and is excluded; pooling it would overstate the treatment.")
    if actual and len(actual) > 1:
        tail += f" The catalog shows more than one difference ({'; '.join(actual)}), so compare the full ads rather than credit one element."
    elif not isolates:
        tail += " The assignment does not isolate the edit, so no single element can be credited."
    else:
        tail += " Randomized arms with the rest held fixed, so the result can be credited to this change."
    return f"Changed: {varied} " + ". ".join(bits) + "." + tail


# --------------------------------------------------------- proposed tests ---
def settle_lag_days(cells: list[Cell]) -> int:
    """Observed days from delivery to the last settled report for the cohorts we rely on."""
    lags = []
    for c in cells:
        for d in c.deliveries:
            last = max([r["reported_on"] for r in c.outcome_refs + c.sec_refs] or [d["delivery_date"]])
            try:
                lags.append((date.fromisoformat(last) - date.fromisoformat(d["delivery_date"])).days)
            except Exception:
                pass
    return max(lags) if lags else 7


def propose_test(req: Request, cons: Constraints, base: Candidate | None, available: float,
                 cells: list[Cell], element: str, change: str) -> dict:
    scope_txt = (base.scope.get("region") or base.scope.get("country")) if base else (cons.test_scope_hint or "eligible")
    ad = base.ad_id if base else "current creative"
    lim = f"{req.operator} {req.limit:g}%"
    goal = {"cost_per_outcome": "lowers cost per " + human(req.success_event),
            "net_value": "raises net contribution per dollar from " + human(req.success_event),
            "max_confirmed_outcomes": "adds confirmed " + human(req.success_event) + " per dollar"}[req.objective]
    t = {"status": "proposed", "comparison_id": None,
         "arms": [f"A: {ad} as approved", f"B: {ad} with {change}"],
         "varied": [element],
         "held_fixed": [f"{scope_txt} audience", "placement", "offer", "CTA", "destination",
                        "delivery dates", "media spend per arm", "random assignment"],
         "decision_rule": (f"Split the eligible {scope_txt} audience at random. After both arms settle, switch to B only if it "
                           f"{goal} and {human(req.secondary_metric)} stays {lim}; otherwise keep A.")}
    if cons.test_min_per_arm is not None:
        cost = 2 * cons.test_min_per_arm + (cons.test_setup_fee or 0)
        t["estimated_cost_usd"] = _clean(cost)
        t["cost_breakdown"] = {"media_per_arm_usd": _clean(cons.test_min_per_arm), "arms": 2,
                               "one_time_fees_usd": _clean(cons.test_setup_fee or 0)}
        t["available_for_test_usd"] = _clean(available)
        t["fits_budget"] = available + 1e-9 >= cost
        if not t["fits_budget"]:
            t["shortfall_usd"] = _clean(cost - available)
    tq = getattr(cons, "test_quote", None)
    if tq:
        import math
        t["signed_quote"] = {k: v for k, v in tq.items() if k != "source_id"}
        if tq.get("source_id"):
            t["quote_source_id"] = tq["source_id"]
        feas = []
        if tq.get("required_per_arm") and tq.get("available_per_arm") is not None:
            t["sample_per_arm_required"] = tq["required_per_arm"]
            t["sample_per_arm_available"] = tq["available_per_arm"]
            t["fits_sample"] = tq["available_per_arm"] >= tq["required_per_arm"]
        if tq.get("start") and tq.get("required_per_arm") and tq.get("per_day") and tq.get("review_days") is not None:
            dd = math.ceil(tq["required_per_arm"] / tq["per_day"])
            res = date.fromisoformat(tq["start"]) + timedelta(days=dd + tq["review_days"])
            t["timing"] = {"start": tq["start"], "delivery_days": dd, "review_days": tq["review_days"],
                           "result_date": res.isoformat(), "deadline": cons.review_date,
                           "method": "start is day zero; add full delivery days, then review days"}
            if cons.review_date:
                t["fits_deadline"] = res.isoformat() <= cons.review_date
    if cons.review_date and not tq:
        lag = settle_lag_days(cells)
        start = date.fromisoformat(req.as_of) + timedelta(days=1)
        ready = start + timedelta(days=lag)
        t["timing"] = {"earliest_launch": start.isoformat(), "delivery_and_reporting_days": lag,
                       "expected_settled_on": ready.isoformat(), "review_date": cons.review_date}
        t["fits_deadline"] = ready.isoformat() <= cons.review_date
    return t


# ------------------------------------------------------------- creative -----
def best_segment(delivery_id: str, as_of: str):
    segs = video_segments(delivery_id, as_of)
    if not segs:
        return None, segs
    def rate(s):
        return (s["cta_clicks"] or 0) / s["playbacks_at_start"] if s["playbacks_at_start"] else 0
    best = max(segs, key=rate)
    return best, segs


def segment_rate(s):
    return r2(100 * (s["cta_clicks"] or 0) / s["playbacks_at_start"]) if s["playbacks_at_start"] else None
