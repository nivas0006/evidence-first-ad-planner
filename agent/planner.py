"""Deterministic plan core: eligibility, caps, objective ranking and budget allocation.

The LLM layer never invents numbers. It receives the candidate table built here, and any
allocation it proposes is re-validated by `validate_allocations` before it is written."""
from __future__ import annotations
from dataclasses import dataclass, field
from .evidence import Request, Cell, get_scopes, get_ads, scope_cells, active_limit, passes


@dataclass
class Constraints:
    """Request-specific rules read from the question text (by the LLM, or the rule parser)."""
    min_outcomes: int | None = None              # "Require at least N confirmed outcomes"
    unit_values: dict = field(default_factory=dict)   # ad_id -> contribution per unit
    shared_caps: list = field(default_factory=list)   # [{"ads": [...], "cap": x}]
    test_min_per_arm: float | None = None
    test_setup_fee: float | None = None
    test_scope_hint: str | None = None            # region named for the test slot
    reference_delivery: str | None = None         # peer extract named in the request
    review_date: str | None = None
    excluded_ads: list = field(default_factory=list)
    required_ads: list = field(default_factory=list)
    required_creative: str | None = None          # "Placement approval requires ... to use X"
    creative_match: dict = field(default_factory=dict)  # ad_id -> bool (LLM/VLM or text match)
    fixed_options: dict | None = None             # fixed booking options from a signed media plan
    test_quote: dict | None = None                # signed test terms read from a clearance record
    zero_review: str | None = None                # "Require zero live-mode misroutes in the separate ... review"
    reservation_mode: bool = False                # "full-budget alternatives ... positive net value"
    single_block: bool = False                    # "Book at most one complete block at its signed amount"
    worst_case: dict = field(default_factory=dict)  # cohort-bound override for a pending secondary
    blocked: dict = field(default_factory=dict)   # (ad_id, scope_id) -> reason (failed signed creative clearance)
    zero_count_test_ad: str | None = None
    wants_test: bool = False
    wants_creative: bool = False
    notes: list = field(default_factory=list)


@dataclass
class Candidate:
    cell: Cell
    scope: dict
    cap: float | None
    limit_row: dict | None
    reasons: list
    ok: bool

    @property
    def ad_id(self): return self.cell.ad_id

    @property
    def scope_id(self): return self.scope["scope_id"]


def unit_value(req: Request, cons: Constraints, ad_id: str):
    if ad_id in cons.unit_values:
        return cons.unit_values[ad_id]
    if req.outcome_value is not None:
        return req.outcome_value - (req.incentive_cost or 0.0)
    return None


def score(req: Request, cons: Constraints, c: Cell):
    """Higher is better. Every objective is judged per dollar of observed spend so that
    cells with different historical spend are comparable."""
    if not c.spend or c.outcomes is None:
        return None
    if req.objective == "net_value":
        v = unit_value(req, cons, c.ad_id)
        if v is None:
            return None
        return (v * c.outcomes - c.spend) / c.spend
    if req.objective == "max_confirmed_outcomes":
        return c.outcomes / c.spend
    return (c.outcomes / c.spend) if c.outcomes else None   # cost_per_outcome -> lowest CPO


def evaluate_scope(req: Request, cons: Constraints, scope: dict, ads: dict) -> list[Candidate]:
    out = []
    cells = scope_cells(scope["scope_id"], req, ads)
    for ad_id, cell in cells.items():
        reasons = []
        ok = True
        if ads[ad_id]["ad_source"] != "campaign":
            ok = False; reasons.append("peer ad (benchmark only)")
        if not scope.get("eligible"):
            ok = False; reasons.append("scope not eligible")
        if cell.outcome_status != "confirmed":
            ok = False; reasons.append(f"qualifying outcome {cell.outcome_status} at cutoff")
        elif not cell.outcomes:
            ok = False; reasons.append("zero confirmed qualifying outcomes")
        wc = cons.worst_case
        if wc and cell.sec_status == "pending" and cell.sec_den == wc["cohort"]:
            worst = 100.0 * (wc["observed"] + wc["unresolved"]) / wc["cohort"]
            cell.worst_case = {"best_pct": round(100.0 * wc["observed"] / wc["cohort"], 2), "worst_pct": round(worst, 2),
                               "tolerable_additional": max(0, int((req.limit / 100.0) * wc["cohort"] + 1e-9) - wc["observed"])}
            if passes(worst, req.operator, req.limit) is False:
                ok = False; reasons.append(f"worst-case secondary {worst:.2f}% fails {req.operator} {req.limit:g}%")
        elif cell.sec_status != "confirmed":
            ok = False; reasons.append(f"secondary metric {cell.sec_status} at cutoff")
        elif passes(cell.sec_rate, req.operator, req.limit) is False:
            ok = False; reasons.append(f"secondary {cell.sec_rate:.2f}% fails {req.operator} {req.limit:g}%")
        if cons.min_outcomes and (cell.outcomes or 0) < cons.min_outcomes:
            ok = False; reasons.append(f"fewer than {cons.min_outcomes} confirmed outcomes")
        if cons.zero_review:
            zr = zero_review_status(cell, cons.zero_review, req.as_of)
            cell.zero_review = zr
            if zr["status"] != "confirmed":
                ok = False; reasons.append(f"separate {zr['metric'] or cons.zero_review} review {zr['status']} at cutoff")
            elif zr["numerator"] != 0:
                ok = False; reasons.append(f"separate {zr['metric']} review has {zr['numerator']} of {zr['denominator']} (zero required)")
        if (ad_id, scope["scope_id"]) in cons.blocked:
            ok = False; reasons.append(cons.blocked[(ad_id, scope["scope_id"])])
        if ad_id in cons.excluded_ads:
            ok = False; reasons.append("excluded by request constraint")
        if cons.required_ads and ad_id not in cons.required_ads:
            ok = False; reasons.append("not the ad named by the request")
        if cons.required_creative and cons.creative_match and not cons.creative_match.get(ad_id, False):
            ok = False; reasons.append(f"creative does not show the required '{cons.required_creative}'")
        lim, _future = active_limit(scope["scope_id"], ad_id, req.as_of)
        if cons.reservation_mode and lim is not None:
            import re
            m = re.search(r"[Cc]ontribution is \$([\d.]+) per qualifying", lim["reason"])
            if m:
                cons.unit_values[ad_id] = float(m.group(1)) - (req.incentive_cost or 0.0)
        cap = scope.get("max_spend_usd")
        if lim is not None and lim["max_spend_usd"] is not None:
            cap = lim["max_spend_usd"] if cap is None else min(cap, lim["max_spend_usd"])
        if lim is not None and lim["remaining_capacity"] is not None and cell.cpo:
            cap_units = lim["remaining_capacity"] * cell.cpo
            cap = cap_units if cap is None else min(cap, cap_units)
        if cap is not None and cap <= 0:
            ok = False; reasons.append("no spend clearance (cap $0)")
        if score(req, cons, cell) is None and ok:
            ok = False; reasons.append("objective value not computable")
        out.append(Candidate(cell, scope, cap, lim, reasons, ok))
    return out


def zero_review_status(cell, phrase: str, as_of: str) -> dict:
    """Find the secondary metric named by a 'require zero <phrase>' rule and read its latest report."""
    from . import data
    words = {_stem(w) for w in phrase.lower().replace("-", " ").split() if len(w) > 2}
    best = None
    for d in cell.deliveries:
        rows = data.index("secondary_reports", "delivery_id").get(d["delivery_id"], [])
        for metric in {r["metric"] for r in rows}:
            mt = {_stem(w) for w in metric.split("_")}
            sc = len(words & mt)
            if sc >= 2 and (best is None or sc > best[0]):
                best = (sc, metric)
    if best is None:
        return {"metric": None, "status": "unavailable", "numerator": None, "denominator": None, "refs": []}
    metric = best[1]
    num = den = 0; status = "confirmed"; refs = []
    for d in cell.deliveries:
        rows = [r for r in data.index("secondary_reports", "delivery_id").get(d["delivery_id"], [])
                if r["metric"] == metric and r["reported_on"] <= as_of]
        if not rows:
            status = "unavailable"; continue
        r = max(rows, key=lambda r: (r["reported_on"], r["report_id"]))
        refs.append(r["report_id"])
        if r["numerator"] is None:
            status = "pending"
        else:
            num += r["numerator"]; den += r["denominator"] or 0
    return {"metric": metric, "status": status, "numerator": num if status == "confirmed" else None,
            "denominator": den, "refs": refs}


def solve_fixed_options(req, cons, cands):
    """Enumerate combinations of fixed options (each at most once, bundle exclusive with the buys it
    overlaps). Keep combos inside budget, scope and ad caps, the combined projected secondary limit and
    any per-market cap; pick the most projected outcomes, then the lower spend."""
    from itertools import combinations
    fo = cons.fixed_options
    opts = fo["options"]
    def cell_for(part):
        for c in cands:
            if c.ad_id == part["ad"] and (c.scope.get("region") or "").lower() == part["region"].lower() and c.scope.get("eligible"):
                return c
        return None
    best = None
    log = []
    for k in range(1, len(opts) + 1):
        for combo in combinations(range(len(opts)), k):
            chosen = [opts[i] for i in combo]
            if fo["bundle_exclusive"] and any(o.get("bundle") for o in chosen) and len(chosen) > 1:
                continue
            parts = [p for o in chosen for p in o["parts"]]
            spend = sum(p["usd"] for p in parts)
            why = None
            if spend > req.budget + 1e-9:
                why = "over budget"
            per_cell = {}
            for p in parts:
                c = cell_for(p)
                if c is None:
                    why = why or f"no eligible scope for {p['ad']} in {p['region']}"; continue
                per_cell.setdefault((c.ad_id, c.scope_id), [c, 0.0])[1] += p["usd"]
            for (a, sid), (c, amt) in per_cell.items():
                if c.cap is not None and amt > c.cap + 1e-9:
                    why = why or f"{a} in {sid} exceeds cap ${c.cap:g}"
            un = sum(p["uninstalls"] for p in parts); ins = sum(p["installs"] for p in parts)
            rate = 100.0 * un / ins if ins else None
            if passes(rate, req.operator, req.limit) is False:
                why = why or f"combined projected secondary {rate:.2f}% fails"
            if fo["market_cap_pct"] is not None:
                for p in parts:
                    r = 100.0 * p["uninstalls"] / p["installs"] if p["installs"] else 0
                    if r > fo["market_cap_pct"] + 1e-9:
                        why = why or f"{p['region']} projected {r:.2f}% exceeds the {fo['market_cap_pct']:g}% market cap"
            outc = sum(p["outcomes"] for p in parts)
            log.append({"options": [o["name"] for o in chosen], "spend": spend, "outcomes": outc,
                        "secondary_pct": round(rate, 2) if rate is not None else None, "feasible": why is None, "why_not": why})
            if why is None and (best is None or (outc, -spend) > best[0]):
                best = ((outc, -spend), chosen, per_cell)
    fo["evaluated"] = log
    if best is None:
        return [], _clean(req.budget)
    _, chosen, per_cell = best
    fo["chosen"] = [o["name"] for o in chosen]
    allocs = [{"ad_variant_id": a, "scope": {"scope_id": sid}, "allocation_usd": _clean(amt)} for (a, sid), (c, amt) in per_cell.items()]
    return allocs, _clean(req.budget - sum(x[1] for x in per_cell.values()))


def reservation_projection(req, cons, c: Candidate):
    import math
    uv = unit_value(req, cons, c.ad_id)
    if uv is None or not c.cell.spend or c.cell.outcomes is None:
        return None
    price = c.limit_row["max_spend_usd"] if (c.limit_row and c.limit_row.get("max_spend_usd")) else req.budget
    proj = math.floor(price / c.cell.spend * c.cell.outcomes + 1e-9)
    return {"reservation_usd": _clean(price), "projected_outcomes": proj, "unit_net_contribution_usd": round(uv, 2),
            "incentive_per_outcome_usd": req.incentive_cost or 0, "projected_net_value_usd": round(proj * uv - price, 2),
            "method": "floor(price / historical spend x historical outcomes) x (signed contribution - incentive) - price",
            "status": "projected", "source_id": c.limit_row["limit_id"] if c.limit_row else None}


def block_projection(c: Candidate):
    """Projected qualifying outcomes for buying the whole signed block (rounded down)."""
    import math
    if c.limit_row is None or c.limit_row.get("max_spend_usd") in (None, 0) or not c.cell.spend or c.cell.outcomes is None:
        return None, None
    block = c.limit_row["max_spend_usd"]
    return block, math.floor(block / c.cell.spend * c.cell.outcomes + 1e-9)


def plan(req: Request, cons: Constraints):
    ads = get_ads(req.campaign_id)
    scopes = get_scopes(req)
    cands: list[Candidate] = []
    for s in scopes:
        cands.extend(evaluate_scope(req, cons, s, ads))
    ok = [c for c in cands if c.ok]
    if cons.fixed_options:
        res = solve_fixed_options(req, cons, cands)
        if res is not None:
            return res[0], res[1], cands
    if cons.reservation_mode:
        best = None
        for c in ok:
            r = reservation_projection(req, cons, c)
            if r is None or r["reservation_usd"] > req.budget + 1e-9:
                continue
            if r["projected_net_value_usd"] > 0 and (best is None or r["projected_net_value_usd"] > best[0]):
                best = (r["projected_net_value_usd"], c, r["reservation_usd"])
        if best is None:
            return [], _clean(req.budget), cands
        _, c, price = best
        return ([{"ad_variant_id": c.ad_id, "scope": {"scope_id": c.scope_id}, "allocation_usd": _clean(price)}],
                _clean(req.budget - price), cands)
    if cons.single_block:
        best = None
        for c in ok:
            block, proj = block_projection(c)
            scope_cap = c.scope.get("max_spend_usd")
            if block is None or block > req.budget + 1e-9 or (scope_cap is not None and block > scope_cap + 1e-9):
                continue
            key = (proj, -block)
            if best is None or key > best[0]:
                best = (key, c, block)
        if best is None:
            return [], _clean(req.budget), cands
        _, c, block = best
        return ([{"ad_variant_id": c.ad_id, "scope": {"scope_id": c.scope_id}, "allocation_usd": _clean(block)}],
                _clean(req.budget - block), cands)
    ok.sort(key=lambda c: (-score(req, cons, c.cell), c.scope_id, c.ad_id))
    remaining = round(req.budget, 2)
    scope_used: dict = {}
    shared_used = [0.0 for _ in cons.shared_caps]
    allocs = []
    funded_scopes = set()
    for c in ok:
        if remaining <= 0:
            break
        if any(a["ad_variant_id"] == c.ad_id and a["scope"]["scope_id"] == c.scope_id for a in allocs):
            continue
        # A placement can take a second variant only for the room an ad-specific limit
        # left unused on the better variant (scope cap still binds overall).
        scope_cap = c.scope.get("max_spend_usd")
        room = c.cap if c.cap is not None else remaining
        if scope_cap is not None:
            room = min(room, scope_cap - scope_used.get(c.scope_id, 0))
        for i, sc in enumerate(cons.shared_caps):
            if c.ad_id in sc["ads"]:
                room = min(room, sc["cap"] - shared_used[i])
        amt = round(min(room, remaining), 2)
        if amt <= 0:
            continue
        for i, sc in enumerate(cons.shared_caps):
            if c.ad_id in sc["ads"]:
                shared_used[i] += amt
        allocs.append({"ad_variant_id": c.ad_id, "scope": {"scope_id": c.scope_id}, "allocation_usd": _clean(amt)})
        scope_used[c.scope_id] = scope_used.get(c.scope_id, 0) + amt
        funded_scopes.add(c.scope_id)
        remaining = round(remaining - amt, 2)
    return allocs, _clean(remaining), cands


def _clean(x):
    x = round(float(x), 2)
    return int(x) if x == int(x) else x


STOP = set("the a an and or of to for with use uses using creative copy wording message visual video still image "
           "shipped existing ad ads that this its in on at by from no".split())


def _stem(w: str) -> str:
    for suf in ("ing", "es", "ed", "s", "e"):
        if len(w) > 4 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def _tokens(t: str) -> set:
    import re
    return {_stem(w) for w in re.findall(r"[a-z0-9]+", (t or "").lower()) if w not in STOP and len(w) > 1}


def text_creative_match(requirement: str, ads: dict) -> dict:
    """Offline fallback for 'placement requires creative X': token overlap between the
    requirement and each campaign ad's copy, CTA and media file name. The LLM/VLM path
    replaces this with a judgement on the actual copy and pixels."""
    req = _tokens(requirement)
    neg = set()
    import re
    m = re.search(r"\bno ([a-z]+)", requirement.lower())
    if m:
        neg.add(m.group(1)); req.discard(m.group(1))
    scores = {}
    for a, ad in ads.items():
        if ad["ad_source"] != "campaign":
            continue
        toks = _tokens(f"{ad['ad_copy']} {ad['cta']}")
        ftoks = _tokens(re.sub(r"\d+", " ", ad["media_path"].split("/")[-1]))
        allt = toks | ftoks
        sc = len(req & allt) + len(req & ftoks) - 2 * len(neg & allt)
        scores[a] = sc
    best = max(scores.values()) if scores else 0
    return {a: (best > 0 and s == best) for a, s in scores.items()}
