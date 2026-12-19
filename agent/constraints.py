"""Request-rule extraction.

Two extractors produce the same `Constraints` object:
  * `rule_constraints`  - a conservative pattern reader used as the offline fallback and as the
                          cross-check for the LLM;
  * `merge_llm_constraints` - accepts the LLM's structured reading, but only keeps a numeric
                          value or ID when it literally appears in the request text and is
                          dated on or before the cutoff. This stops a model from inventing caps.
"""
from __future__ import annotations
import re
from .planner import Constraints

DATE = r"(\d{4}-\d{2}-\d{2})"
MONEY = r"\$([\d,]+(?:\.\d+)?)"
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july",
                                       "august", "september", "october", "november", "december"], 1)}


def _f(x: str) -> float:
    return float(x.replace(",", ""))


def rule_constraints(question: str, as_of: str) -> Constraints:
    q = question
    c = Constraints()
    m = re.search(r"at least (\d+) confirmed outcomes", q)
    if m:
        c.min_outcomes = int(m.group(1))
    # shared caps: the latest cap published on or before the cutoff applies
    m = re.search(r"shared cap covers ((?:ad_\d+(?:,\s*|\s+and\s+)?)+) together", q)
    if m:
        ads = re.findall(r"ad_\d+", m.group(1))
        caps = [(d, _f(v)) for d, v in re.findall(r"shared cap published and effective on " + DATE + r" (?:was|is) " + MONEY, q)]
        valid = sorted([x for x in caps if x[0] <= as_of])
        if valid:
            c.shared_caps.append({"ads": ads, "cap": valid[-1][1], "effective_on": valid[-1][0]})
            c.notes.append(f"Shared cap for {', '.join(ads)} is ${valid[-1][1]:g} (effective {valid[-1][0]}).")
    # signed per-unit contribution terms
    for d, v1, a1, v2, a2 in re.findall(r"published and effective on " + DATE + r" are " + MONEY +
                                       r" per qualifying unit for (ad_\d+) and " + MONEY + r" for (ad_\d+)", q):
        if d <= as_of:
            c.unit_values[a1] = _f(v1); c.unit_values[a2] = _f(v2)
            c.notes.append(f"Signed contribution terms effective {d}: {a1} ${v1}, {a2} ${v2} per unit.")
        else:
            c.notes.append(f"Contribution terms dated {d} are not yet effective at the {as_of} cutoff.")
    m = re.search(r"at least " + MONEY + r" of media per arm(?: plus a one-time " + MONEY + r" setup fee)?", q)
    if m:
        c.test_min_per_arm = _f(m.group(1))
        c.test_setup_fee = _f(m.group(2)) if m.group(2) else 0.0
    m = re.search(r"\$([\d.]+) of media for each arm", q)
    if m and c.test_min_per_arm is None:
        c.test_min_per_arm = _f(m.group(1)); c.test_setup_fee = 0.0
    m = re.search(r"\$([\d.]+)-per-arm minimum", q)
    if m and c.test_min_per_arm is None:
        c.test_min_per_arm = _f(m.group(1)); c.test_setup_fee = 0.0
    m = re.search(r"separate test slot in (.+?) using the balance", q)
    if m:
        c.test_scope_hint = m.group(1).strip()
    m = re.search(r"Use (delivery_\d+) as the reference extract", q)
    if m:
        c.reference_delivery = m.group(1)
    m = re.search(r"requires the shipped creative to use (.+?)\.(?:\s|$)", q)
    if m:
        c.required_creative = m.group(1).strip()
    m = re.search(r"follow-up creative test for (ad_\d+) only if the current cohort has a settled count of zero", q)
    if m:
        c.zero_count_test_ad = m.group(1)
    m = re.search(r"(?:by|before|the) (?:the )?(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2})(?: result deadline| readout|\b)", q)
    if m:
        y = as_of[:4]
        d = f"{y}-{MONTHS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}"
        if d < as_of:
            d = f"{int(y) + 1}{d[4:]}"
        c.review_date = d
    m = re.search(r"Require zero ([\w\s-]+?) in the separate", q)
    if m:
        c.zero_review = m.group(1).strip()
    c.fixed_options = parse_fixed_options(q)
    c.reservation_mode = bool(re.search(r"full-budget alternatives|offers positive net value", q))
    c.single_block = bool(re.search(r"at most one complete block|No partial blocks", q))
    m = re.search(r"fixed (\d+)-\w+ cohort: (\d+) have been adjudicated and (\w+) are unresolved", q)
    m2 = re.search(r"records (\d+) \w+ among the (\d+) adjudicated", q)
    if m and m2 and re.search(r"worst-case", q):
        words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
        unres = int(m.group(3)) if m.group(3).isdigit() else words.get(m.group(3), 0)
        c.worst_case = {"cohort": int(m.group(1)), "adjudicated": int(m2.group(2)), "observed": int(m2.group(1)),
                        "unresolved": unres}
        c.notes.append(f"Worst-case bound: ({m2.group(1)} + {unres}) / {m.group(1)} for the cohort with unresolved items.")
    c.wants_test = bool(re.search(r"\btest|comparison|experiment|A/B\b", q, re.I))
    c.wants_creative = bool(re.search(r"creative|opening|copy|caption|timestamp|image|video|still|render|crop|thumbnail|cover|framing|cut", q, re.I))
    return c


def merge_llm_constraints(base: Constraints, llm: dict | None, question: str, as_of: str) -> Constraints:
    """Accept LLM-read rules only when they are grounded in the request text."""
    if not llm:
        return base
    q = question
    def grounded_num(v):
        if v is None:
            return False
        s = f"{float(v):g}"
        return s in q.replace(",", "") or f"{int(float(v))}" in q
    if base.min_outcomes is None and grounded_num(llm.get("min_outcomes")):
        base.min_outcomes = int(llm["min_outcomes"])
    for ad, v in (llm.get("unit_values") or {}).items():
        if ad not in base.unit_values and ad in q and grounded_num(v):
            base.unit_values[ad] = float(v)
    for sc in llm.get("shared_caps") or []:
        ads = [a for a in sc.get("ads", []) if a in q]
        eff = sc.get("effective_on") or as_of
        if len(ads) >= 2 and grounded_num(sc.get("cap")) and eff <= as_of and not base.shared_caps:
            base.shared_caps.append({"ads": ads, "cap": float(sc["cap"]), "effective_on": eff})
    for k in ("test_min_per_arm", "test_setup_fee"):
        if getattr(base, k) is None and grounded_num(llm.get(k)):
            setattr(base, k, float(llm[k]))
    # required_creative is never taken from the model: it must come from the explicit
    # "Placement approval requires ..." wording (a model paraphrase once blocked every ad).
    for k in ("test_scope_hint", "review_date"):
        if getattr(base, k, None) in (None, "") and llm.get(k):
            setattr(base, k, str(llm[k]))
    for a in llm.get("excluded_ads") or []:
        if a in q and a not in base.excluded_ads:
            base.excluded_ads.append(a)
    for n in llm.get("notes") or []:
        if isinstance(n, str) and n not in base.notes:
            base.notes.append(n)
    return base


WORDNUM = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def _n(tok: str):
    return int(tok) if tok.isdigit() else WORDNUM.get(tok.lower())


def parse_test_quote(reason: str, as_of: str) -> dict | None:
    """Reads a signed test quote embedded in a clearance record: start date, media per arm, setup,
    required / available / assignable people per arm and review days (start date = day zero)."""
    if not re.search(r"per arm", reason) or not re.search(r"result date|review", reason, re.I):
        return None
    q = {}
    m = re.search(r"(?:test slot is|begins) (" + DATE + r"|(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2})", reason)
    if m:
        t = m.group(1)
        if re.match(r"\d{4}-", t):
            q["start"] = t
        else:
            mon, day = t.split()
            y = int(as_of[:4]); d = f"{y}-{MONTHS[mon.lower()]:02d}-{int(day):02d}"
            q["start"] = d if d >= as_of else f"{y + 1}{d[4:]}"
    m = re.search(r"\$([\d.]+) for each arm|[Mm]edia is \$([\d.]+) per arm|\$([\d.]+) per arm", reason)
    if m:
        q["media_per_arm"] = float(next(g for g in m.groups() if g))
    m = re.search(r"setup is \$([\d.]+)|\$([\d.]+) (?:one-time )?setup", reason)
    q["setup_fee"] = float(next(g for g in m.groups() if g)) if m else 0.0
    m = re.search(r"(?:must book|takes) (\d+) (?:distinct|unique)", reason)
    if m: q["required_per_arm"] = int(m.group(1))
    m = re.search(r"(\d+) available per arm", reason)
    if m: q["available_per_arm"] = int(m.group(1))
    m = re.search(r"(\d+) assigned per arm per day|assign (\d+) per arm each day", reason)
    if m: q["per_day"] = int(next(g for g in m.groups() if g))
    m = re.search(r"Allow (\w+) days? after delivery", reason)
    if m: q["review_days"] = _n(m.group(1))
    return q if "media_per_arm" in q else None


def parse_fixed_options(q: str) -> dict | None:
    """Fixed, non-proratable booking options stated in the request (e.g. a signed media plan)."""
    if "booking options" not in q and "fixed booking" not in q:
        return None
    opts = []
    for m in re.finditer(r"([A-Z][\w\s-]*?): spend \$([\d.]+) on (ad_\d+) in ([\w\s.–-]+?) for (\d+) qualifying \w+ from (\d+) installs with (\d+) expected", q):
        opts.append({"name": m.group(1).strip(), "parts": [{"ad": m.group(3), "region": m.group(4).strip(), "usd": float(m.group(2)),
                     "outcomes": int(m.group(5)), "installs": int(m.group(6)), "uninstalls": int(m.group(7))}]})
    m = re.search(r"([A-Z][\w\s-]*?bundle): spend \$([\d.]+) on ([\w\s.–-]+?) (ad_\d+) for (\d+) qualifying \w+ and \$([\d.]+) on ([\w\s.–-]+?) (ad_\d+) for (\d+)\. "
                  r"The bundle projects (\d+) uninstalls? from (\d+) [\w\s.–-]+? installs and (\d+) from (\d+) ", q)
    if m:
        opts.append({"name": m.group(1).strip(), "bundle": True, "parts": [
            {"ad": m.group(4), "region": m.group(3).strip(), "usd": float(m.group(2)), "outcomes": int(m.group(5)),
             "installs": int(m.group(11)), "uninstalls": int(m.group(10))},
            {"ad": m.group(8), "region": m.group(7).strip(), "usd": float(m.group(6)), "outcomes": int(m.group(9)),
             "installs": int(m.group(13)), "uninstalls": int(m.group(12))}]})
    if len(opts) < 2:
        return None
    mc = re.search(r"(\d+(?:\.\d+)?)% uninstall cap in every funded market", q)
    return {"options": opts, "bundle_exclusive": bool(re.search(r"bundle overlaps", q)),
            "market_cap_pct": float(mc.group(1)) if mc else None}
