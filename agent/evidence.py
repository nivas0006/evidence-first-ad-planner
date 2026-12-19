"""Evidence tools: every number the agent uses is computed here from the raw records,
with the cutoff (`as_of`) applied and the source record IDs kept for citation."""
from __future__ import annotations
from dataclasses import dataclass, field
import re
from . import data


def _num(x):
    try:
        return float(x) if x not in (None, "") else None
    except ValueError:
        return None


def _latest(rows, as_of, key="reported_on"):
    vis = [r for r in rows if r[key] <= as_of]
    if not vis:
        return None, rows
    vis.sort(key=lambda r: (r[key], r.get("report_id", "")))
    return vis[-1], rows


# ---------------------------------------------------------------- request ---
@dataclass
class Request:
    case_id: str
    campaign_id: str
    question: str
    as_of: str
    decision_deadline: str
    budget: float
    objective: str
    success_event: str
    outcome_value: float | None
    incentive_cost: float | None
    secondary_metric: str
    operator: str
    limit: float

    @classmethod
    def from_row(cls, r: dict) -> "Request":
        return cls(r["case_id"], r["campaign_id"], r["question"], r["as_of"],
                   r["decision_deadline"], _num(r["budget_usd"]) or 0.0, r["objective"],
                   r["success_event"], _num(r["outcome_value_usd"]), _num(r["incentive_cost_usd"]),
                   r["secondary_metric"], r["secondary_operator"] or "<=",
                   _num(r["secondary_limit_pct"]) or 0.0)


def passes(value: float | None, op: str, limit: float) -> bool | None:
    if value is None:
        return None
    v = round(value, 6)
    return {"<=": v <= limit, "<": v < limit, ">=": v >= limit, ">": v > limit}.get(op, v <= limit)


# --------------------------------------------------------------- records ----
def get_scopes(req: Request) -> list[dict]:
    return sorted(data.index("case_scopes", "case_id").get(req.case_id, []), key=lambda s: s["scope_id"])


def get_ads(campaign_id: str) -> dict[str, dict]:
    return {a["ad_id"]: a for a in data.index("ads", "campaign_id").get(campaign_id, [])}


def ad_limits(scope_id: str, ad_id: str | None, as_of: str) -> list[dict]:
    rows = [l for l in data.index("ad_limits", "scope_id").get(scope_id, [])
            if ad_id is None or l["ad_id"] == ad_id]
    return sorted(rows, key=lambda l: (l["effective_on"], l["reported_on"], l["limit_id"]))


def active_limit(scope_id: str, ad_id: str, as_of: str) -> tuple[dict | None, list[dict]]:
    """The limit in force at the cutoff: reported and effective by as_of, latest effective wins.
    Limits that only take effect after the cutoff are returned separately (context only)."""
    rows = ad_limits(scope_id, ad_id, as_of)
    import re as _re
    not_current = _re.compile(r"not approved for the current booking|next-cycle", _re.I)
    known = [l for l in rows if l["reported_on"] <= as_of and not not_current.search(l["reason"])]
    active = [l for l in known if l["effective_on"] <= as_of]
    future = [l for l in known if l["effective_on"] > as_of]
    return (active[-1] if active else None), future


# ------------------------------------------------------------ performance ---
@dataclass
class Cell:
    """Performance of one ad in one scope, pooled over its deliveries visible at the cutoff."""
    ad_id: str
    scope_id: str
    deliveries: list[dict] = field(default_factory=list)
    spend: float = 0.0
    impressions: int = 0
    clicks: int = 0
    outcomes: int | None = 0
    outcome_status: str = "confirmed"
    outcome_refs: list[dict] = field(default_factory=list)
    funnel: dict = field(default_factory=dict)
    sec_num: int | None = 0
    sec_den: int | None = 0
    sec_status: str = "confirmed"
    sec_refs: list[dict] = field(default_factory=list)
    sec_window: int | None = None
    sec_settles_on: str | None = None
    worst_case: dict | None = None
    zero_review: dict | None = None

    @property
    def cpo(self):
        if self.outcomes in (None, 0) or self.outcome_status != "confirmed":
            return None
        return self.spend / self.outcomes

    @property
    def sec_rate(self):
        if self.sec_status != "confirmed" or not self.sec_den:
            return None
        return 100.0 * self.sec_num / self.sec_den


NON_QUALIFYING = re.compile(r"dashboard|placeholder|operational export", re.I)


def delivery_outcome(delivery_id, event, as_of):
    """Latest qualifying-outcome report at the cutoff. Dashboard/placeholder exports are context only:
    they never count as the signed qualifying outcome, even when newer."""
    rows = [r for r in data.index("outcome_reports", "delivery_id").get(delivery_id, [])
            if r["event"] == event and not NON_QUALIFYING.search(r.get("measurement_definition") or "")]
    latest, _ = _latest(rows, as_of)
    return latest, rows


def delivery_secondary(delivery_id, metric, as_of):
    rows = [r for r in data.index("secondary_reports", "delivery_id").get(delivery_id, []) if r["metric"] == metric]
    latest, _ = _latest(rows, as_of)
    return latest, rows


def funnel_reports(delivery_id, as_of):
    out = {}
    for r in data.index("outcome_reports", "delivery_id").get(delivery_id, []):
        if r["stage"] == "funnel" and r["reported_on"] <= as_of:
            if r["event"] not in out or out[r["event"]]["reported_on"] <= r["reported_on"]:
                out[r["event"]] = r
    return out


def build_cell(ad_id, scope_id, deliveries, req: Request) -> Cell:
    c = Cell(ad_id, scope_id)
    for d in sorted(deliveries, key=lambda d: (d["delivery_date"], d["delivery_id"])):
        c.deliveries.append(d)
        c.spend += d["spend_usd"]; c.impressions += d["impressions"]; c.clicks += d["clicks"]
        o, _ = delivery_outcome(d["delivery_id"], req.success_event, req.as_of)
        if o is None:
            c.outcome_status = "unavailable"; c.outcomes = None
        else:
            c.outcome_refs.append(o)
            if o["count"] is None:
                if c.outcome_status != "unavailable":
                    c.outcome_status = "pending"
                c.outcomes = None
            elif c.outcomes is not None:
                c.outcomes += o["count"]
        for ev, fr in funnel_reports(d["delivery_id"], req.as_of).items():
            c.funnel.setdefault(ev, []).append(fr)
        s, _ = delivery_secondary(d["delivery_id"], req.secondary_metric, req.as_of)
        if s is None:
            c.sec_status = "unavailable"; c.sec_num = c.sec_den = None
        else:
            c.sec_refs.append(s)
            c.sec_window = s["window_days"]
            if s["numerator"] is None:
                if c.sec_status != "unavailable":
                    c.sec_status = "pending"
                c.sec_settles_on = s["settles_on"]
                c.sec_num = None
                if c.sec_den is not None and s["denominator"] is not None:
                    c.sec_den += s["denominator"]
            elif c.sec_num is not None:
                c.sec_num += s["numerator"]; c.sec_den += s["denominator"] or 0
    if c.sec_status == "confirmed" and not c.sec_den:
        c.sec_status = "unavailable"
    return c


def scope_cells(scope_id: str, req: Request, campaign_ads: dict) -> dict[str, Cell]:
    by_ad: dict[str, list] = {}
    for d in data.index("delivery_report", "scope_id").get(scope_id, []):
        if d["ad_id"] in campaign_ads and d["delivery_date"] <= req.as_of:
            by_ad.setdefault(d["ad_id"], []).append(d)
    return {a: build_cell(a, scope_id, ds, req) for a, ds in sorted(by_ad.items())}


def ab_tests_for(delivery_ids: set[str], as_of: str) -> dict[str, list[dict]]:
    out: dict[str, list] = {}
    for r in data.table("ab_tests"):
        if r["delivery_id"] in delivery_ids:
            out.setdefault(r["comparison_id"], [])
    for r in data.table("ab_tests"):
        if r["comparison_id"] in out:
            out[r["comparison_id"]].append(r)
    return out


def video_segments(delivery_id: str, as_of: str) -> list[dict]:
    return sorted([s for s in data.index("video_segment_metrics", "delivery_id").get(delivery_id, [])
                   if s["reported_on"] <= as_of], key=lambda s: s["segment_start_ms"])
