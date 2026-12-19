# Token usage and cost report

Run: `LLM anthropic/claude-sonnet-5-5` over **500 requests** (the run that produced the submitted `output.csv`).
Wall time: 15.0 s. LLM call failures (fell back to the evidence-built field): 4.

| Provider | Model | Calls (cached) | Input tokens | Output tokens | Total tokens | Est. cost (USD) |
|---|---|---|---|---|---|---|
| anthropic | claude-sonnet-5-5 | 1087 (1084) | 1,887,855 | 900,967 | 2,788,822 | 12.79 |
| **Total** | | **1087** | **1,887,855** | **900,967** | **2,788,822** | **12.79** |

- Average tokens per request: **5,578** (input 3,776, output 1,802).
- Estimated total cost: **$12.79**; per request: **$0.0256** (n = 500).
- Prices used (USD per million input/output tokens): claude-sonnet-5-5: $2/$10 (list prices; override with `PRICE_INPUT_PER_MTOK` / `PRICE_OUTPUT_PER_MTOK`). Calls served from the local cache are listed but cost nothing on a rerun; they are priced here as if made, so the estimate is an upper bound.

## Calls by agent step

| Step | Calls | Input tokens | Output tokens |
|---|---|---|---|
| check_clearance | 91 | 122,485 | 20,109 |
| interpret_request | 497 | 492,048 | 255,848 |
| write_plan | 499 | 1,273,322 | 625,010 |
