"""Campaign-plan agent.

Loop per request:
  1. get_request / get_brief            - client goal, budget, cutoff, secondary limit
  2. interpret_request (LLM + rules)    - special rules: min outcomes, shared caps, unit values,
                                          test prices/dates, required creative (VLM-checked)
  3. get_scopes / query_performance     - eligible markets, caps, pooled cell metrics at as_of
  4. get_ad_limits                      - signed/provisional/future clearances
  5. plan_allocation (deterministic)    - rank by objective, enforce limit, caps, budget
  6. get_ab_tests / get_video_segments / inspect_creative / get_peer_reference
  7. write_plan (LLM)                   - findings, test design, creative brief, rationale
  8. validate_row                       - IDs, arithmetic, limits; LLM text is dropped if invalid
Every step is recorded in a per-case trace (code/traces/<case_id>.json).
"""
from __future__ import annotations
import json, re
from pathlib import Path
from . import data
from .evidence import (Request, get_scopes, get_ads, scope_cells, active_limit, ad_limits, passes,
                       ab_tests_for, video_segments, delivery_outcome, delivery_secondary)
from .planner import Constraints, plan, score, text_creative_match, _clean
from .constraints import rule_constraints, merge_llm_constraints, parse_test_quote
from .builder import (metric_entry, analyze_test, propose_test, best_segment, segment_rate, mmss,
                      human, fdate, r2)
from .media import creative_views
from . import prompts

OUT_COLS = ["case_id", "allocations_json", "unallocated_budget_usd", "decision_metrics_json",
            "creative_recommendations_json", "comparisons_json", "evidence_refs_json", "rationale"]


class Trace:
    def __init__(self, case_id):
        self.case_id = case_id
        self.steps = []

    def log(self, tool, args, result):
        self.steps.append({"step": len(self.steps) + 1, "tool": tool, "args": args, "result": result})

    def dump(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"case_id": self.case_id, "steps": self.steps}, indent=1, default=str))


class Refs:
    def __init__(self):
        self.items: dict[str, str] = {}

    def add(self, sid, detail):
        if sid and sid not in self.items:
            self.items[sid] = detail

    def out(self):
        return [{"source_id": k, "detail": v} for k, v in self.items.items()]


def _first_line(t):
    for ln in (t or "").splitlines():
        if ln.strip():
            return ln.strip()
    return ""


def _scope_name(s):
    return s.get("region") or s.get("country")


def run_case(row: dict, llm=None, trace_dir: Path | None = None) -> tuple[dict, dict]:
    req = Request.from_row(row)
    tr = Trace(req.case_id)
    refs = Refs()
    ads = get_ads(req.campaign_id)
    brief = data.brief_text(req.campaign_id)
    tr.log("get_request", {"case_id": req.case_id}, {"budget": req.budget, "as_of": req.as_of, "objective": req.objective,
                                                     "success_event": req.success_event, "secondary": f"{req.secondary_metric} {req.operator} {req.limit}"})
    tr.log("get_brief", {"campaign_id": req.campaign_id}, {"chars": len(brief), "title": brief.splitlines()[0] if brief else None})
    obj_txt = {"cost_per_outcome": "Lower cost per", "net_value": "Maximize net value from",
               "max_confirmed_outcomes": "Maximize confirmed"}[req.objective]
    refs.add(req.case_id, f"{obj_txt} {human(req.success_event)}. Budget ${req.budget:g}, evidence cutoff {fdate(req.as_of)}, "
                          f"{human(req.secondary_metric)} {req.operator} {req.limit:g}%.")

    # ---- scopes and the ads that actually ran there
    scopes = get_scopes(req)
    tr.log("get_scopes", {"case_id": req.case_id}, [{k: s[k] for k in ("scope_id", "region", "eligible", "max_spend_usd", "audience", "os", "language", "age_band")} for s in scopes])
    ran = {}
    for s in scopes:
        for d in data.index("delivery_report", "scope_id").get(s["scope_id"], []):
            if d["ad_id"] in ads and d["delivery_date"] <= req.as_of:
                ran[d["ad_id"]] = ads[d["ad_id"]]

    # ---- interpret the request (rules first, LLM second, grounded merge)
    cons = rule_constraints(req.question, req.as_of)
    tr.log("parse_request_rules", {"question": req.question[:120] + "..."}, _cons_dict(cons))
    llm_read = None
    if llm is not None and llm.enabled:
        creative_block, imgs = "", []
        if cons.required_creative:
            lines = []
            for a, ad in sorted(ran.items()):
                info, im = creative_views(ad, [0, 2000])
                lines.append(f"- {a}: media={info['media_type']} file={info['media_path']} frames={info.get('frames_ms')}")
                imgs += im[:1]
            creative_block = ("Images attached in this order (one per ad):\n" + "\n".join(lines) + "\n")
            tr.log("inspect_creative", {"ads": sorted(ran)}, {"images": [str(p.name) for p in imgs]})
        ad_lines = "\n".join(f"- {a}: copy=\"{(ad['ad_copy'] or '')[:220]}\" cta={ad['cta']} media={ad['media_path'] or 'none'}"
                             for a, ad in sorted(ran.items()))
        llm_read = llm.json_call("interpret_request", prompts.INTERPRET_SYSTEM,
                                 prompts.INTERPRET_USER.format(case_id=req.case_id, as_of=req.as_of, question=req.question,
                                                               objective=req.objective, success_event=req.success_event,
                                                               secondary_metric=req.secondary_metric, operator=req.operator,
                                                               limit=req.limit, ads=ad_lines, creative_block=creative_block),
                                 images=imgs, max_tokens=900)
        tr.log("interpret_request_llm", {"model": llm.model}, llm_read)
        cons = merge_llm_constraints(cons, llm_read, req.question, req.as_of)
    if cons.required_creative:
        match = None
        if llm_read and isinstance(llm_read.get("creative_match"), dict):
            m = {a: bool(v) for a, v in llm_read["creative_match"].items() if a in ran}
            if any(m.values()):
                match = m
        if match is None:
            match = text_creative_match(cons.required_creative, ran)
            tr.log("match_required_creative_text", {"requirement": cons.required_creative}, match)
        else:
            tr.log("match_required_creative_vlm", {"requirement": cons.required_creative}, match)
        cons.creative_match = match

    # ---- signed creative clearances: check the creative that actually played (VLM)
    clearance_notes = check_clearances(req, scopes, ran, llm, tr, cons)

    # ---- performance, limits and the allocation
    allocs, unalloc, cands = plan(req, cons)
    for s in scopes:
        cs = [c for c in cands if c.scope_id == s["scope_id"]]
        tr.log("query_performance", {"scope_id": s["scope_id"], "as_of": req.as_of},
               [{"ad": c.ad_id, "deliveries": [d["delivery_id"] for d in c.cell.deliveries], "spend": c.cell.spend,
                 "outcomes": c.cell.outcomes, "outcome_status": c.cell.outcome_status,
                 "secondary": [c.cell.sec_num, c.cell.sec_den, c.cell.sec_status], "cap": c.cap,
                 "fundable": c.ok, "why_not": c.reasons} for c in cs])
        lims = ad_limits(s["scope_id"], None, req.as_of)
        if lims:
            tr.log("get_ad_limits", {"scope_id": s["scope_id"]}, [{k: l[k] for k in ("limit_id", "ad_id", "max_spend_usd", "remaining_capacity", "effective_on", "reported_on")} for l in lims])
    if cons.fixed_options:
        tr.log("solve_fixed_options", {"options": [o["name"] for o in cons.fixed_options["options"]]}, cons.fixed_options.get("evaluated"))
    tr.log("plan_allocation", {"objective": req.objective, "budget": req.budget,
                               "constraints": _cons_dict(cons)}, {"allocations": allocs, "unallocated": unalloc})

    funded = {(a["ad_variant_id"], a["scope"]["scope_id"]) for a in allocs}
    elig_scopes = [s for s in scopes if s["eligible"]]
    elig_ids = {s["scope_id"] for s in elig_scopes}

    # ---- decision metrics + citations for every candidate in an eligible scope
    metrics = []
    order = sorted([c for c in cands if c.scope_id in elig_ids],
                   key=lambda c: ((c.ad_id, c.scope_id) not in funded, not c.ok, c.scope_id,
                                  -(score(req, cons, c.cell) or -1e9)))
    for s in scopes:
        nm = _scope_name(s)
        if s["eligible"]:
            refs.add(s["scope_id"], f"Eligible placement in {nm} ({s['audience']}; {s['os'] or ''} {s['language'] or ''} {s['age_band'] or ''}). "
                                    f"Spend cap ${s['max_spend_usd']:g}." if s["max_spend_usd"] is not None else f"Eligible placement in {nm}.")
        elif any(c.scope_id == s["scope_id"] for c in cands):
            refs.add(s["scope_id"], f"{nm} scope ({s['audience']}; age {s['age_band']}, {s['os']}) is not eligible for this booking; its results cannot be funded.")
    for c in order:
        metrics.append(metric_entry(req, cons, c))
        cell = c.cell
        nm = _scope_name(c.scope)
        for o in cell.outcome_refs:
            refs.add(o["report_id"], f"{nm} {c.ad_id}: " + (f"{o['count']} {human(req.success_event)} reported {fdate(o['reported_on'])}" if o["count"] is not None
                                                            else f"{human(req.success_event)} pending, expected {fdate(o['settles_on'])}")
                     + (f" ({o['measurement_definition']})" if o.get("measurement_definition") else ""))
        for sr in cell.sec_refs:
            refs.add(sr["report_id"], f"{nm} {c.ad_id}: {human(req.secondary_metric)} " +
                     (f"{sr['numerator']} of {sr['denominator']} over {sr['window_days']} days" if sr["numerator"] is not None
                      else f"pending at cutoff, expected {fdate(sr['settles_on'])}"))
        if cell.zero_review:
            for rid in cell.zero_review["refs"]:
                refs.add(rid, f"{nm} {c.ad_id}: separate {human(cell.zero_review['metric'] or '')} review "
                              + (f"{cell.zero_review['numerator']} of {cell.zero_review['denominator']}" if cell.zero_review['status'] == 'confirmed' else cell.zero_review['status']))
        if c.limit_row is not None:
            l = c.limit_row
            refs.add(l["limit_id"], f"{c.ad_id} in {nm}: limit ${l['max_spend_usd']:g} effective {fdate(l['effective_on'])}. {l['reason']}"
                     if l["max_spend_usd"] is not None else f"{c.ad_id} in {nm}: capacity {l['remaining_capacity']} units. {l['reason']}")
        _, future = active_limit(c.scope_id, c.ad_id, req.as_of)
        for l in future:
            refs.add(l["limit_id"], f"{c.ad_id} in {nm}: ${l['max_spend_usd']:g} only from {fdate(l['effective_on'])}, after the cutoff, so not usable today.")
    if cons.fixed_options and cons.fixed_options.get("evaluated") and metrics:
        for m in metrics:
            if (m["ad_variant_id"], m["scope"]["scope_id"]) in funded:
                m["fixed_option_evaluation"] = {"chosen": cons.fixed_options.get("chosen"),
                                                "options": cons.fixed_options["evaluated"], "status": "projected"}
                break
    for c in cands:
        if (c.ad_id, c.scope_id) in funded:
            for d in c.cell.deliveries:
                refs.add(d["delivery_id"], f"{c.ad_id} ran in {_scope_name(c.scope)} on {fdate(d['delivery_date'])}: ${d['spend_usd']:g} spent, "
                                           f"{d['impressions']:,} impressions, {d['clicks']:,} clicks.")
            refs.add(c.ad_id, f"Funded creative: \"{_first_line(ads[c.ad_id]['ad_copy'])[:140]}\" CTA {ads[c.ad_id]['cta']}.")

    for (aid, sid), n in clearance_notes.items():
        v = n.get("verdict")
        refs.add(n["limit_id"], f"Signed clearance for {aid} in {sid}: {n['requirement'][:220]}"
                 + (f" Played window {mmss(n['played_window_ms'][0])}–{mmss(n['played_window_ms'][1])}." if n.get("played_window_ms") else "")
                 + (f" Check: {'meets' if v is True else 'fails' if v is False else 'not verified'}"
                    + (f" ({n.get('observed')})" if n.get("observed") else "") + "." if v in (True, False) else " Visual check not run offline."))
    # cite every delivery behind a compared cell (runner-ups and ineligible look-alikes included)
    for c in cands:
        for d in c.cell.deliveries:
            refs.add(d["delivery_id"], f"{c.ad_id} ran in {_scope_name(c.scope)}"
                                       f"{'' if c.scope.get('eligible') else ' (ineligible scope)'} on {fdate(d['delivery_date'])}: "
                                       f"${d['spend_usd']:g} spent, {d['impressions']:,} impressions, {d['clicks']:,} clicks.")
    # ads and peer brands the request names
    for a in sorted(set(re.findall(r"ad_\d+", req.question))):
        if a in ads:
            refs.add(a, f"Named in the request: \"{_first_line(ads[a]['ad_copy'])[:120]}\" ({ads[a]['ad_source']}).")
    for a, ad in sorted(ads.items()):
        if ad["ad_source"] == "peer" and ad["brand"] and ad["brand"].split()[0].strip("’'") in req.question:
            refs.add(a, f"Peer creative ({ad['brand']}): \"{_first_line(ad['ad_copy'])[:140]}\"")
            for d in data.table("delivery_report"):
                if d["ad_id"] == a and d["delivery_date"] <= req.as_of:
                    outs = [o for o in data.index("outcome_reports", "delivery_id").get(d["delivery_id"], []) if o["reported_on"] <= req.as_of]
                    refs.add(d["delivery_id"], f"{ad['brand']} peer delivery {fdate(d['delivery_date'])}: ${d['spend_usd']:g}; reports "
                             + (", ".join(f"{o['event']}={o['count']}" for o in outs) or "none")
                             + ". Different brand, offer and measurement, so a reference rather than a benchmark.")

    # ---- completed comparisons visible at cutoff
    all_dids = {d["delivery_id"] for s in scopes for d in data.index("delivery_report", "scope_id").get(s["scope_id"], [])}
    comparisons, late_tests = [], []
    for cid_, rows in sorted(ab_tests_for(all_dids, req.as_of).items()):
        if max(r["reported_on"] for r in rows) > req.as_of:
            late_tests.append(cid_)
            continue
        comp, crefs = analyze_test(cid_, rows, req, cons)
        comparisons.append(comp)
        refs.add(cid_, f"Completed comparison reported {fdate(comp['reported_on'])}: {comp['varied'][0]}")
        for sid, det in crefs:
            refs.add(sid, det)
        for arm in comp["arm_results"]:
            for a in arm["ad_ids"]:
                if a in ads:
                    refs.add(a, f"{arm['arm_id']} of {cid_}: \"{_first_line(ads[a]['ad_copy'])[:120]}\" ({ads[a]['media_path'].split('/')[-1] or 'text only'}).")
        tr.log("get_ab_test", {"comparison_id": cid_}, comp["arm_results"])
    if late_tests:
        tr.log("get_ab_test", {"excluded_after_cutoff": late_tests}, "reported after as_of; not used")

    # ---- video segments for deliveries in eligible scopes
    seg_lines, seg_best = [], []
    for c in cands:
        if c.scope_id not in elig_ids:
            continue
        for d in c.cell.deliveries:
            best, segs = best_segment(d["delivery_id"], req.as_of)
            if not segs:
                continue
            tr.log("get_video_segments", {"delivery_id": d["delivery_id"]},
                   [{"id": s["segment_report_id"], "window": f"{mmss(s['segment_start_ms'])}–{mmss(s['segment_end_ms'])}",
                     "cta_per_100": segment_rate(s), "retention": r2(100 * s['playbacks_at_end'] / s['playbacks_at_start']) if s['playbacks_at_start'] else None} for s in segs])
            for s in segs:
                seg_lines.append(f"{s['segment_report_id']} {c.ad_id} {d['delivery_id']} {mmss(s['segment_start_ms'])}–{mmss(s['segment_end_ms'])} "
                                 f"starts={s['playbacks_at_start']} ends={s['playbacks_at_end']} cta={s['cta_clicks']} rate={segment_rate(s)}")
            seg_best.append((c, d, best, segs))

    # ---- deterministic creative recommendations
    creatives = []
    funded_c = [c for c in cands if (c.ad_id, c.scope_id) in funded]
    for c, d, best, segs in seg_best:
        if funded_c and (c.ad_id, c.scope_id) not in funded:
            continue
        first = segs[0]
        ref = f"{mmss(best['segment_start_ms'])}–{mmss(best['segment_end_ms'])}"
        if best["segment_start_ms"] > 0 and (segment_rate(best) or 0) > (segment_rate(first) or 0):
            creatives.append({"ad_variant_id": c.ad_id, "element": "video opening", "reference": ref,
                              "proposed_change": f"Test a cut that opens with the {ref} segment instead of the current {mmss(first['segment_start_ms'])}–{mmss(first['segment_end_ms'])} opening.",
                              "reason": f"That segment drew {segment_rate(best)} CTA clicks per 100 playbacks versus {segment_rate(first)} for the opening. "
                                        f"Fund the edit only if fulfilled outcomes improve in a controlled test.",
                              "source_id": best["segment_report_id"]})
            refs.add(best["segment_report_id"], f"{c.ad_id} {ref} in {d['delivery_id']}: {best['cta_clicks']} CTA clicks from {best['playbacks_at_start']} playbacks "
                                                 f"({segment_rate(best)} per 100), the strongest segment.")
            refs.add(first["segment_report_id"], f"{c.ad_id} opening {mmss(first['segment_start_ms'])}–{mmss(first['segment_end_ms'])} in {d['delivery_id']}: "
                                                  f"{first['cta_clicks']} CTA clicks from {first['playbacks_at_start']} playbacks ({segment_rate(first)} per 100).")
            for sg in segs:
                refs.add(sg["segment_report_id"], f"{c.ad_id} {mmss(sg['segment_start_ms'])}–{mmss(sg['segment_end_ms'])} in {d['delivery_id']}: "
                                                  f"{sg['playbacks_at_start']} starts, {sg['playbacks_at_end']} reaching the end, {sg['cta_clicks']} CTA clicks.")
            refs.add(c.ad_id, f"Video creative {ads[c.ad_id]['media_path'].split('/')[-1]}; strongest CTA segment at {ref}.")
            break
    if not creatives and funded_c and any(k in clearance_notes for k in [(c.ad_id, c.scope_id) for c in funded_c]):
        c = next(c for c in funded_c if (c.ad_id, c.scope_id) in clearance_notes)
        n = clearance_notes[(c.ad_id, c.scope_id)]
        win = n.get("played_window_ms")
        creatives.append({"ad_variant_id": c.ad_id, "element": "approved footage/asset (keep)",
                          "reference": n.get("reference") or (f"{mmss(win[0])}–{mmss(win[1])}" if win else (ads[c.ad_id]["media_path"] or "copy")),
                          "proposed_change": "Ship the delivered asset, caption and CTA unchanged so the signed clearance still applies.",
                          "reason": (n.get("observed") or "The signed handoff covers the delivered package") + f" ({n['limit_id']}).",
                          "source_id": n["limit_id"]})
    if not creatives and funded_c and (cons.wants_creative or cons.required_creative):
        c = funded_c[0]
        ad = ads[c.ad_id]
        line = _first_line(ad["ad_copy"])[:160]
        creatives.append({"ad_variant_id": c.ad_id, "element": "approved creative (keep)",
                          "reference": f"“{line}”" + (f" / {ad['media_path'].split('/')[-1]}" if ad["media_path"] else ""),
                          "proposed_change": "Keep this creative unchanged for the funded placement" +
                                             (f"; it carries the required {cons.required_creative}." if cons.required_creative else "."),
                          "reason": "It is the eligible variant with the best settled result that meets the secondary limit.",
                          "source_id": c.ad_id})

    # ---- peer reference
    peer_txt = "none"
    if cons.reference_delivery:
        d = next((x for x in data.table("delivery_report") if x["delivery_id"] == cons.reference_delivery), None)
        if d:
            pad = next((a for a in data.table("ads") if a["ad_id"] == d["ad_id"]), {})
            pscope = next((s for s in data.table("case_scopes") if s["scope_id"] == d["scope_id"]), {})
            outs = [o for o in data.index("outcome_reports", "delivery_id").get(d["delivery_id"], []) if o["reported_on"] <= req.as_of]
            evs = "; ".join(f"{o['event']}={o['count']} ({o['measurement_definition'] or 'no definition'})" for o in outs)
            comparable = (pad.get("ad_source") == "campaign" and any(o["event"] == req.success_event and o["count"] is not None for o in outs)
                          and pscope.get("eligible") == 1)
            why = []
            if pad.get("ad_source") == "peer":
                why.append(f"it is a {pad.get('brand')} peer ad")
            if not any(o["event"] == req.success_event for o in outs):
                why.append(f"it reports {', '.join(sorted({o['event'] for o in outs})) or 'no outcome'} rather than {human(req.success_event)}")
            if pscope and not pscope.get("eligible"):
                why.append(f"its scope ({pscope.get('region')}, {pscope.get('audience')}) is not bookable for this client")
            peer_txt = (f"{d['delivery_id']} ({pad.get('brand')}, {pad.get('ad_source')}, {d['ad_id']}) ran {d['delivery_date']} in {pscope.get('region')}: "
                        f"${d['spend_usd']:g}, {d['impressions']} impressions, {d['clicks']} clicks; reports: {evs}. "
                        f"Comparable benchmark: {'yes' if comparable else 'no'}" + (f" because {'; '.join(why)}." if why else "."))
            refs.add(d["delivery_id"], f"Reference extract: {pad.get('brand')} {d['ad_id']} {fdate(d['delivery_date'])}. "
                                       + ("Usable as a benchmark." if comparable else "Not a usable benchmark: " + "; ".join(why) + "."))
            if d["ad_id"] not in refs.items and pad:
                refs.add(d["ad_id"], f"Reference creative ({pad.get('brand')}): \"{(pad.get('ad_copy') or '')[:120]}\"")
            tr.log("get_peer_reference", {"delivery_id": d["delivery_id"]}, peer_txt)

    # ---- signed test quote embedded in an active clearance record
    for c in sorted(cands, key=lambda c: ((c.ad_id, c.scope_id) not in funded, c.scope_id)):
        if c.limit_row is not None and cons.test_quote is None:
            tq = parse_test_quote(c.limit_row["reason"], req.as_of)
            if tq:
                tq["source_id"] = c.limit_row["limit_id"]
                cons.test_quote = tq
                if cons.test_min_per_arm is None:
                    cons.test_min_per_arm = tq["media_per_arm"]; cons.test_setup_fee = tq.get("setup_fee", 0.0)
                cons.wants_test = True
                tr.log("parse_signed_test_quote", {"limit_id": c.limit_row["limit_id"]}, tq)

    # ---- proposed test (deterministic skeleton)
    test_base = None
    if not funded_c:
        pool = [c for c in cands if c.scope_id in elig_ids and score(req, cons, c.cell) is not None]
        if pool:
            test_base = max(pool, key=lambda c: score(req, cons, c.cell))
    if funded_c:
        test_base = funded_c[0]
        if cons.test_scope_hint:
            hint = cons.test_scope_hint.lower()
            for c in funded_c:
                if hint in (_scope_name(c.scope) or "").lower():
                    test_base = c
    proposed = None
    zero_ok = True
    if cons.zero_count_test_ad:
        zc = [c for c in cands if c.ad_id == cons.zero_count_test_ad and c.scope_id in elig_ids]
        zero_ok = any(c.cell.outcome_status == "confirmed" and c.cell.outcomes == 0 for c in zc)
        tr.log("check_zero_count_rule", {"ad": cons.zero_count_test_ad}, {"settled_zero": zero_ok})
    wants_test = (cons.wants_test or cons.test_min_per_arm is not None) and zero_ok
    if wants_test:
        if cons.zero_count_test_ad:
            base_c = next((c for c in cands if c.ad_id == cons.zero_count_test_ad and c.scope_id in elig_ids), test_base)
        else:
            base_c = test_base
        if creatives and creatives[0]["element"] == "video opening":
            el, ch = "video opening", f"the {creatives[0]['reference']} segment moved to the opening"
        else:
            el, ch = "headline / first line of copy", "one rewritten first line that states the qualifying next step"
        proposed = propose_test(req, cons, base_c, float(unalloc), [c.cell for c in funded_c] or [c.cell for c in cands], el, ch)
        tr.log("design_test", {"base_ad": base_c.ad_id if base_c else None}, proposed)

    # ---- LLM writing pass (text only), then merge with validation
    rationale = default_rationale(req, cons, allocs, unalloc, cands, elig_ids, comparisons, late_tests)
    if llm is not None and llm.enabled:
        pack = _pack(req, cons, allocs, unalloc, cands, elig_ids, comparisons, seg_lines, ran, peer_txt, proposed)
        rules = [f"{n['limit_id']} ({aid} @ {sid}): {n['requirement'][:300]} | played {n.get('played_window_ms')} | verdict {n.get('verdict')} {n.get('observed') or ''}"
                 for (aid, sid), n in clearance_notes.items()]
        rules += [f"rule: {x}" for x in cons.notes]
        if cons.required_creative:
            rules.append(f"placement requires: {cons.required_creative}; matching ads: {[a for a, v in cons.creative_match.items() if v]}")
        pack["rules"] = "\n".join(rules) or "none"
        imgs = []
        for c in funded_c[:2]:
            _, im = creative_views(ads[c.ad_id], [0] + [b["segment_start_ms"] for (cc, _, b, _) in seg_best if cc is c][:1])
            imgs += im[:2]
        w = llm.json_call("write_plan", prompts.WRITE_SYSTEM, prompts.WRITE_USER.format(**pack), images=imgs[:3], max_tokens=1800)
        tr.log("write_plan_llm", {"model": llm.model, "images": [p.name for p in imgs[:3]]}, w)
        if w:
            known = set(refs.items) | set(ads) | {c.get("comparison_id") for c in comparisons}
            seg_ids = {l.split()[0] for l in seg_lines}
            known |= seg_ids
            if isinstance(w.get("rationale"), str) and len(w["rationale"]) > 40:
                rationale = w["rationale"].strip()
            for comp in comparisons:
                f = (w.get("findings") or {}).get(comp["comparison_id"])
                if isinstance(f, str) and len(f) > 30:
                    comp["finding"] = f.strip()
            pt = w.get("proposed_test")
            if proposed and isinstance(pt, dict):
                for k in ("arms", "varied", "held_fixed"):
                    if isinstance(pt.get(k), list) and pt[k] and all(isinstance(x, str) for x in pt[k]):
                        proposed[k] = pt[k]
                if isinstance(pt.get("decision_rule"), str) and len(pt["decision_rule"]) > 30:
                    proposed["decision_rule"] = pt["decision_rule"]
            crs = []
            for cr in w.get("creative_recommendations") or []:
                if not isinstance(cr, dict):
                    continue
                aid = cr.get("ad_variant_id")
                if aid is not None and aid not in ads:
                    continue
                if cr.get("source_id") and cr["source_id"] not in known:
                    cr.pop("source_id")
                crs.append({k: cr.get(k) for k in ("ad_variant_id", "element", "reference", "proposed_change", "reason", "source_id") if k in cr})
            if crs:
                creatives = crs
            if isinstance(w.get("peer_note"), str) and cons.reference_delivery and cons.reference_delivery in refs.items:
                refs.items[cons.reference_delivery] += " " + w["peer_note"].strip()

    if proposed:
        comparisons.append(proposed)
    out_comparisons = []
    for comp in comparisons:
        c2 = {k: v for k, v in comp.items() if k not in ("isolates_single_element",)}
        out_comparisons.append(c2)

    row_out = {"case_id": req.case_id,
               "allocations_json": allocs,
               "unallocated_budget_usd": unalloc,
               "decision_metrics_json": metrics,
               "creative_recommendations_json": creatives,
               "comparisons_json": out_comparisons,
               "evidence_refs_json": refs.out(),
               "rationale": rationale}
    issues = validate_row(row_out, req, cons, cands)
    tr.log("validate_row", {}, issues or "ok")
    if trace_dir:
        tr.dump(trace_dir / f"{req.case_id}.json")
    return row_out, {"trace": tr.steps, "issues": issues, "constraints": _cons_dict(cons)}


REQ_WORDS = re.compile(r"\b(requires?|needs?|must|only cleared|cannot|excluded|display only|readable|visible)\b", re.I)


def played_window(delivery_ids: list[str], as_of: str) -> tuple[int, int] | None:
    segs = [s for d in delivery_ids for s in video_segments(d, as_of)]
    if not segs:
        return None
    return min(s["segment_start_ms"] for s in segs), max(s["segment_end_ms"] for s in segs)


def check_clearances(req, scopes, ran, llm, tr, cons) -> dict:
    """For every active ad limit whose reason states a creative requirement, ask the VLM whether the
    creative viewers actually saw (frames from the reported playback window) satisfies it."""
    notes = {}
    for s in scopes:
        if not s["eligible"]:
            continue
        dels = [d for d in data.index("delivery_report", "scope_id").get(s["scope_id"], [])
                if d["ad_id"] in ran and d["delivery_date"] <= req.as_of]
        for ad_id in sorted({d["ad_id"] for d in dels}):
            lim, _ = active_limit(s["scope_id"], ad_id, req.as_of)
            if not lim or not REQ_WORDS.search(lim["reason"]) or (lim["max_spend_usd"] == 0):
                continue
            win = played_window([d["delivery_id"] for d in dels if d["ad_id"] == ad_id], req.as_of)
            times = None
            if win:
                a, b = win
                times = [a + 300, (a + b) // 2, max(a, b - 300)]
            info, imgs = creative_views(ran[ad_id], times or [0, 2500, 6000])
            entry = {"limit_id": lim["limit_id"], "requirement": lim["reason"], "played_window_ms": win,
                     "frames_ms": info.get("frames_ms"), "verdict": None}
            if llm is not None and llm.enabled:
                note = (f"Attached: {len(imgs)} frame(s) from the playback window that actually ran "
                        f"({mmss(win[0])}–{mmss(win[1])})." if win else f"Attached: {len(imgs)} view(s) of the creative.")
                out = llm.json_call("check_clearance", prompts.CLEARANCE_SYSTEM,
                                    prompts.CLEARANCE_USER.format(limit_id=lim["limit_id"], effective_on=lim["effective_on"],
                                                                  reason=lim["reason"], ad_id=ad_id, media_type=info["media_type"],
                                                                  media_path=info["media_path"], copy=(info["copy"] or "")[:400],
                                                                  cta=info["cta"], frames_note=note),
                                    images=imgs[:3], max_tokens=300)
                if out:
                    entry.update({"verdict": out.get("meets_requirement"), "observed": out.get("observed"),
                                  "reference": out.get("reference")})
                    if out.get("meets_requirement") is False:
                        cons.blocked[(ad_id, s["scope_id"])] = f"creative fails signed clearance {lim['limit_id']}: {out.get('observed') or ''}".strip()
            else:
                entry["verdict"] = "unverified (offline: no vision model)"
            notes[(ad_id, s["scope_id"])] = entry
            tr.log("check_clearance", {"ad_id": ad_id, "scope_id": s["scope_id"], "limit_id": lim["limit_id"]}, entry)
    return notes


# ------------------------------------------------------------------ helpers --
def _cons_dict(c: Constraints) -> dict:
    d = {k: v for k, v in c.__dict__.items() if v not in (None, [], {}, False)}
    if "blocked" in d:  # (ad_id, scope_id) keys are not JSON-serializable
        d["blocked"] = {f"{a}@{s}": r for (a, s), r in d["blocked"].items()}
    return d


def default_rationale(req, cons, allocs, unalloc, cands, elig_ids, comparisons, late_tests):
    parts = []
    by = {(c.ad_id, c.scope_id): c for c in cands}
    for a in allocs:
        c = by[(a["ad_variant_id"], a["scope"]["scope_id"])]
        cell = c.cell
        if req.objective == "cost_per_outcome":
            m = f"${cell.cpo:.2f} per {human(req.success_event)}"
        elif req.objective == "net_value":
            from .planner import unit_value
            uv = unit_value(req, cons, c.ad_id)
            m = f"${(uv * cell.outcomes - cell.spend) / cell.spend:.2f} net contribution per $1"
        else:
            m = f"{cell.outcomes} confirmed outcomes on ${cell.spend:g}"
        if cell.worst_case:
            sec_txt = (f"{human(req.secondary_metric)} audit still open: best case {cell.worst_case['best_pct']:g}%, "
                       f"worst case {cell.worst_case['worst_pct']:g}% {req.operator} {req.limit:g}%")
        else:
            sec_txt = f"{human(req.secondary_metric)} {cell.sec_rate:.2f}% {req.operator} {req.limit:g}%"
        if cons.reservation_mode:
            from .planner import reservation_projection
            rp = reservation_projection(req, cons, c)
            m = (f"projected {rp['projected_outcomes']} outcomes x ${rp['unit_net_contribution_usd']:g} net of the ${rp['incentive_per_outcome_usd']:g} incentive "
                 f"- ${rp['reservation_usd']:g} = ${rp['projected_net_value_usd']:g} projected net value")
        if cons.single_block:
            from .planner import block_projection
            blk, proj = block_projection(c)
            m += f"; whole signed block ${blk:g} projects floor({blk:g} / {cell.spend:g} x {cell.outcomes}) = {proj} outcomes"
        parts.append(f"Fund {c.ad_id} in {_scope_name(c.scope)} with ${a['allocation_usd']:g} ({m}; {sec_txt}).")
    rejected = []
    for c in cands:
        if c.scope_id in elig_ids and not c.ok and c.reasons:
            rejected.append(f"{c.ad_id} in {_scope_name(c.scope)}: {c.reasons[0]}")
    if rejected:
        parts.append("Not funded: " + "; ".join(rejected[:4]) + ".")
    if not allocs:
        parts.append("No eligible variant has settled evidence that meets the secondary limit, so the budget stays unallocated.")
    if unalloc:
        parts.append(f"${unalloc:g} stays unallocated because the remaining caps or evidence do not support more spend; "
                     f"it can be released if a pending result settles within the limit or a cap is raised.")
    if late_tests:
        parts.append(f"{', '.join(late_tests)} reported after the cutoff and was not used.")
    if cons.fixed_options and cons.fixed_options.get("evaluated"):
        ev = cons.fixed_options["evaluated"]
        ch = cons.fixed_options.get("chosen")
        best = next((e for e in ev if e["options"] == ch), None)
        if best:
            parts.insert(0, f"Book {' + '.join(ch)}: ${best['spend']:g} for {best['outcomes']} projected qualifying outcomes with a combined "
                            f"projected {human(req.secondary_metric)} of {best['secondary_pct']:g}% ({req.operator} {req.limit:g}%).")
        rej = [f"{' + '.join(e['options'])} ({e['why_not']})" for e in ev if not e["feasible"]][:3]
        if rej:
            parts.append("Rejected: " + "; ".join(rej) + ".")
    return " ".join(parts)


def _pack(req, cons, allocs, unalloc, cands, elig_ids, comparisons, seg_lines, ran, peer_txt, proposed):
    cand_lines = []
    for c in cands:
        cell = c.cell
        cand_lines.append(f"{c.ad_id} @ {c.scope_id} ({_scope_name(c.scope)}, eligible={c.scope.get('eligible')}, cap={c.cap}): "
                          f"deliveries={[d['delivery_id'] for d in cell.deliveries]} spend=${cell.spend:g} outcomes={cell.outcomes}({cell.outcome_status}) "
                          f"cpo={r2(cell.cpo)} secondary={cell.sec_num}/{cell.sec_den}({cell.sec_status}, {r2(cell.sec_rate)}%) "
                          f"ok={c.ok} reasons={c.reasons} refs={[r['report_id'] for r in cell.outcome_refs + cell.sec_refs]}")
    tests = []
    for comp in comparisons:
        tests.append(json.dumps({k: comp[k] for k in ("comparison_id", "varied", "held_fixed", "arm_results", "isolates_single_element")}, default=str))
    creatives = "\n".join(f"- {a}: copy=\"{(ad['ad_copy'] or '')[:300]}\" cta={ad['cta']} media={ad['media_path'] or 'none (text only)'}"
                          for a, ad in sorted(ran.items()))
    return dict(case_id=req.case_id, as_of=req.as_of, budget=f"{req.budget:g}", question=req.question,
                objective=req.objective, success_event=req.success_event, secondary_metric=req.secondary_metric,
                operator=req.operator, limit=f"{req.limit:g}", allocations=json.dumps(allocs), unallocated=unalloc,
                candidates="\n".join(cand_lines) or "none", tests="\n".join(tests) or "none",
                segments="\n".join(seg_lines[:24]) or "none", creatives=creatives or "none", peer=peer_txt,
                proposed=json.dumps(proposed, default=str) if proposed else "none (request does not ask for a test)")


def validate_row(row, req: Request, cons: Constraints, cands) -> list[str]:
    """Hard checks that the evaluator also runs. Returns a list of issues (empty = pass)."""
    issues = []
    by = {(c.ad_id, c.scope_id): c for c in cands}
    total = 0.0
    scope_tot: dict = {}
    for a in row["allocations_json"]:
        key = (a["ad_variant_id"], a["scope"]["scope_id"])
        c = by.get(key)
        total += a["allocation_usd"]
        scope_tot[key[1]] = scope_tot.get(key[1], 0) + a["allocation_usd"]
        if c is None:
            issues.append(f"{key} has no evidence"); continue
        if not c.ok:
            issues.append(f"{key} funded but not fundable: {c.reasons}")
        if c.cap is not None and a["allocation_usd"] > c.cap + 1e-6:
            issues.append(f"{key} exceeds cap {c.cap}")
    for sid, t in scope_tot.items():
        cap = next((c.scope.get("max_spend_usd") for c in cands if c.scope_id == sid), None)
        if cap is not None and t > cap + 1e-6:
            issues.append(f"{sid} total {t} exceeds scope cap {cap}")
    for sc in cons.shared_caps:
        t = sum(a["allocation_usd"] for a in row["allocations_json"] if a["ad_variant_id"] in sc["ads"])
        if t > sc["cap"] + 1e-6:
            issues.append(f"shared cap {sc['cap']} exceeded ({t})")
    if abs(total + float(row["unallocated_budget_usd"]) - req.budget) > 0.01:
        issues.append(f"budget does not reconcile: {total} + {row['unallocated_budget_usd']} != {req.budget}")
    if float(row["unallocated_budget_usd"]) < -1e-6:
        issues.append("negative unallocated budget")
    return issues
