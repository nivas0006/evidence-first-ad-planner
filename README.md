# Are the Campaigns Working? — campaign-plan agent

An agent that decides, for each of 500 client requests, which ads to fund, in which placements and for how much. It can also recommend a creative edit or a test, and it explains what would change the plan. All numbers come from tools that read the supplied records. A multimodal LLM interprets each request's special rules, checks creatives against signed placement requirements by looking at the actual frames and images, and writes the analysis. A validator re-checks every plan before it is written, and an independent evaluator grades every case.

## Quick start

```bash
# from the repository root (Python 3.10+, ffmpeg on PATH or `pip install imageio-ffmpeg`)
pip install -r code/requirements.txt          # only opencv-python-headless + imageio-ffmpeg

export ANTHROPIC_API_KEY=...                  # or OPENAI_API_KEY=...  (never commit keys)
# optional: LLM_PROVIDER=anthropic|openai  LLM_MODEL=<model id>  LLM_WORKERS=6
python3 code/main.py                          # -> ./output.csv, code/traces/*.json, code/runs/*
python3 code/evaluation/main.py               # -> code/evaluation/evaluation.md + usage_report.md
```

Without a key, or with `--offline`, the same command runs the deterministic tool path. The allocations and metrics come out the same; only the LLM-written text and the vision checks are skipped. The calibration run on the worked samples is:

```bash
python3 code/main.py --requests dataset/sample_marketing_requests.csv --out code/runs/sample_output.csv
python3 code/evaluation/reference_check.py code/runs/sample_output.csv dataset/sample_output.csv
```

## Architecture

```
main.py ──► agent/agent.py  run_case()   one request at a time, every step logged to traces/<case>.json
              │
              ├─ get_request / get_brief              brief + request columns
              ├─ parse_request_rules (constraints.py) min outcomes, shared caps, unit values, test prices,
              │  interpret_request (LLM, grounded)    review dates, required creative, fixed blocks/options…
              ├─ check_clearance (VLM)                signed clearance text vs. frames from the window that played
              ├─ get_scopes / query_performance       evidence.py: pooled cells at as_of, latest report wins
              ├─ get_ad_limits                        provisional / signed / future-dated / next-cycle limits
              ├─ plan_allocation (planner.py)         rank, enforce limit & caps, fill budget, special modes
              ├─ get_ab_test (builder.py)             arm results, refill exclusion, catalog diff of the arms
              ├─ get_video_segments / inspect_creative CTA clicks per 100 playbacks, frames via ffmpeg
              ├─ get_peer_reference                   is the peer a comparable benchmark?
              ├─ design_test                          arms, held fixed, cost, balance, timing
              ├─ write_plan (LLM)                     findings, test design, creative brief, rationale
              └─ validate_row                         IDs, caps, budget reconciliation, limits
```

**The division of labour is the main design decision.** Funding decisions in this dataset depend on exact arithmetic and on cutoff discipline: pending reports, superseded snapshots, future-dated limits. An LLM doing that arithmetic itself would be the main source of errors. So the tools compute every number, and the LLM works where judgement is needed:

| Step | Who | Why |
|---|---|---|
| Read the request's special rules | rules + LLM, merged only if the value literally appears in the request and is dated by `as_of` | stops a model from inventing caps |
| Does the creative that played meet the signed requirement? | VLM on frames from the reported playback window (or the still) | needs pixels: a readable checkout, a visible product, a crop |
| Which ad carries the creative a placement requires? | VLM/LLM; stemmed token overlap with file-name weighting offline | wording plus visual |
| Findings, test design, creative brief, rationale | LLM, over a pre-computed evidence pack; unknown IDs dropped | judgement and language |
| Metrics, eligibility, caps, allocation, test cost and timing | deterministic tools | exact and auditable |

## Decision rules the agent applies (derived from the brief and checked against the 37 worked plans)

- **Cutoff**: for each delivery, the latest report with `reported_on <= as_of` replaces earlier snapshots. A null count means *pending*. Dashboard and placeholder exports never count as the qualifying outcome. A/B tests reported after `as_of` are not used.
- **Fundable cell** (ad × scope): eligible client scope, campaign (not peer) ad, a settled qualifying-outcome count above zero, a settled secondary metric that passes the operator and limit, and a non-zero clearance. Request rules such as minimum outcomes or a required creative also apply, and so does a VLM clearance verdict.
- **Caps**: the lowest of the scope cap, the active ad limit (reported *and* effective by `as_of`; "next-cycle / not approved for the current booking" terms are excluded) and any shared cap.
- **Ranking**: lowest cost per outcome; outcomes per dollar for `max_confirmed_outcomes`; net contribution per dollar for `net_value` (outcomes × unit value − spend).
- **Allocation**: fund the best cells first up to their caps. A second variant may take a placement only for the room an ad-specific limit left unused. Money that no evidence supports stays unallocated.
- **Special modes** (detected from the request text): one complete signed block with floor-projected outcomes; full-budget reservations judged on projected net value after incentives; fixed media-plan options with combined and per-market secondary checks; worst-case bounds for unresolved audit cohorts; a separate zero-tolerance review.

## How the agent uses comparisons

1. Finds every completed A/B test that touches the case's deliveries and was reported by `as_of`.
2. Reports both arms: spend, qualifying outcomes, cost per outcome, the secondary numerator/denominator, and which arms meet the limit or are still pending.
3. **Pools an arm only when its deliveries share the assignment roster.** A "refill" delivery recorded outside the panel (audience expansion, unlinked roster, open QR list) is excluded and reported, because pooling it overstates the treatment (case_219).
4. **Verifies the change against the ad catalog** (copy, CTA, media). If the arms differ in more than the recorded element, for example a hidden CTA change, the finding compares the full ads and credits no single element.
5. When more evidence would change the decision, it proposes a test with arms, the element varied, what is held fixed and a decision rule on both metrics. When prices are given, it adds both arms plus one-time fees and compares them with the post-rollout balance. Signed test quotes give the timing (start = day zero + delivery days + review days) and the sample feasibility.

## How the evaluator reviews decisions (`evaluation/main.py`)

It is independent of the agent: it does not import it and recomputes every metric with its own SQL. Each case gets **PASS / PASS_WITH_WARNINGS / FAIL**:

- **Evidence**: request cited; every cited ID exists; nothing reported after `as_of`; no other case's scopes.
- **Reasoning**: every decision-metric row recomputed (primary, secondary rate, `meets_limit`); analyzed comparisons exist, are dated by the cutoff and use recorded arms; priced tests are checked (both arms + fees vs. balance); creative sources exist; every number in the rationale must appear in the plan's evidence.
- **Decision**: budget reconciles; eligibility; scope, ad and shared caps; settled secondary inside the limit (or the request's worst-case bound); one-block rules; an optimality warning if a fundable cell kept room while money stayed idle.
- **Self-test**: it breaks copies of real plans on purpose (overspend, ineligible scope, wrong metric, late citation, unreconciled budget) and reports the catch rate.
- **Reference agreement**: field-by-field agreement with `dataset/sample_output.csv`.

## Results (offline deterministic path; the LLM run reports its own numbers in the regenerated reports)

| Check | Result |
|---|---|
| Worked samples: allocations / unallocated exact | 37/37 · 37/37 |
| Worked samples: primary / secondary / meets_limit values | 270/270 each |
| Worked samples: evidence-ref recall | 0.997 |
| Scored run: contract (header, 500 unique case_ids) | pass |
| Scored run: evaluator verdicts | 500 PASS, 0 FAIL |
| Evaluator self-test | all mutations caught |

## Reproducibility, cost and nondeterminism

- The tool path is fully deterministic.
- LLM calls use temperature 0 (Anthropic) and are **cached on disk** (`code/.llm_cache/`) by a hash of the prompt and images, so a rerun reproduces the same text at no cost. Provider-side nondeterminism can still change wording on a cold cache. It cannot change allocations, because those are never taken from the model.
- If an LLM call fails, the evidence-built field is kept and the case still completes. `code/runs/output_meta.json` counts the failures.
- Token usage per call is logged and summarised in `evaluation/usage_report.md`. Set `PRICE_INPUT_PER_MTOK` / `PRICE_OUTPUT_PER_MTOK` to your model's list price for the cost estimate. Typical load is about 2–3 calls per request, plus a few images.

## Files

```
code/
  main.py                    entry point (writes ./output.csv)
  requirements.txt  .env.example
  agent/  data.py evidence.py planner.py constraints.py builder.py media.py llm.py prompts.py agent.py
  evaluation/  main.py reference_check.py mock_llm.py evaluation.md usage_report.md
  traces/      one JSON trace per scored case (tool calls, inputs, outputs)
  runs/        run metadata, usage ledger, sample-run output
```

Known limitations: one multi-slot test-inventory request (case_433) is left to the LLM. Offline, the creative-requirement check uses text matching instead of vision.
