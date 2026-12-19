"""Prompts. Kept short and structured: the model reasons over a pre-computed evidence pack,
so it never has to do arithmetic, and it returns strict JSON."""

INTERPRET_SYSTEM = """You are a senior performance-marketing analyst at an agency. You read a client's
budget request and turn its special rules into structured constraints. Only report rules that the
request text actually states. Never invent numbers. Return one JSON object and nothing else."""

INTERPRET_USER = """Request ({case_id}, decision cutoff {as_of}):
\"\"\"{question}\"\"\"

Client objective: {objective}; qualifying outcome: {success_event};
secondary limit: {secondary_metric} {operator} {limit}%.

Campaign ads that ran in this request's markets:
{ads}

{creative_block}
Return JSON with these keys (use null or [] when the request does not say):
{{
 "min_outcomes": int|null,                     // e.g. "Require at least 9 confirmed outcomes"
 "unit_values": {{"ad_x": number}},             // signed per-unit contribution terms effective by the cutoff
 "shared_caps": [{{"ads": ["ad_x","ad_y"], "cap": number, "effective_on": "YYYY-MM-DD"}}],  // the cap in force at the cutoff
 "test_min_per_arm": number|null, "test_setup_fee": number|null,
 "test_scope_hint": str|null,                  // market named for a separate test slot
 "review_date": "YYYY-MM-DD"|null,             // date a test result must be usable by
 "required_creative": str|null,                // creative the placement approval requires
 "creative_match": {{"ad_x": true|false}},       // for each listed ad: does its actual copy/image/video satisfy required_creative?
 "excluded_ads": ["ad_x"],                     // ads the request explicitly rules out
 "asks_for_test": bool, "asks_for_creative_edit": bool, "asks_for_peer_benchmark": bool,
 "notes": ["short statement of any other rule that affects funding"]
}}"""

WRITE_SYSTEM = """You are a senior performance-marketing strategist writing the client-facing parts of a
budget plan. The allocation and every number in the evidence pack were computed from the agency's
records and already passed budget, eligibility and limit checks: do not change them, do not add new
numbers, and do not cite IDs that are not in the pack. Credit a creative element only when a
completed comparison isolated it (randomized arms with everything else held fixed). Ground every
creative idea in a specific timestamp, image detail or copy line from the pack. Be concise and
concrete. Return one JSON object and nothing else."""

WRITE_USER = """REQUEST {case_id} (cutoff {as_of}, budget ${budget}):
\"\"\"{question}\"\"\"
Objective: {objective}. Qualifying outcome: {success_event}. Secondary limit: {secondary_metric} {operator} {limit}%.

FINAL ALLOCATION (fixed): {allocations}
UNALLOCATED: ${unallocated}

CANDIDATES (per ad x scope, evidence at cutoff; ok=fundable):
{candidates}

COMPLETED COMPARISONS AT CUTOFF:
{tests}

VIDEO SEGMENTS (CTA clicks per 100 playbacks at segment start):
{segments}

CREATIVES:
{creatives}

PEER REFERENCE:
{peer}

SIGNED CLEARANCES / REQUEST RULES:
{rules}

PROPOSED TEST SKELETON (costs/timing computed; you may rewrite wording only):
{proposed}

Write JSON:
{{
 "rationale": "2-4 plain sentences: what is funded where and why, which candidates were rejected and why (limit, pending, cap, eligibility), what would change the plan",
 "findings": {{"<comparison_id>": "what the completed test showed: per-arm primary and secondary results, which arms met the limit, what changed, and whether a single element can be credited"}},
 "proposed_test": {{"element": "...", "arms": ["A: ...", "B: ..."], "varied": ["..."], "held_fixed": ["..."], "decision_rule": "switch to B only if ... and <secondary> stays within limit after both arms settle"}} or null,
 "creative_recommendations": [{{"ad_variant_id": "ad_x" or null, "action": "keep|edit|new", "element": "...", "reference": "timestamp mm:ss–mm:ss, image detail, or exact copy line", "proposed_change": "...", "reason": "...", "source_id": "id from the pack"}}],
 "peer_note": "one sentence on whether the peer result is a fair benchmark, or null"
}}"""


CLEARANCE_SYSTEM = """You are a creative-compliance reviewer for an ad agency. You check whether the creative
that actually ran satisfies a signed placement requirement. Judge only what is visible in the attached
frames/image and the given copy. If the evidence is insufficient, answer null. Return JSON only."""

CLEARANCE_USER = """Signed placement requirement ({limit_id}, effective {effective_on}):
\"\"\"{reason}\"\"\"

Creative {ad_id}: media={media_type} file={media_path}
Copy: \"{copy}\"
CTA: {cta}
{frames_note}

Return JSON:
{{"meets_requirement": true|false|null,
  "observed": "one sentence on what the frames/image/copy actually show that decides it",
  "reference": "the decisive timestamp (mm:ss) or image detail or copy line"}}"""
