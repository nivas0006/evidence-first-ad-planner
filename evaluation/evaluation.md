# Evaluation report

Evaluator: `code/evaluation/main.py` (independent SQL recomputation; does not import the agent).

## Contract checks

- Header matches the output contract: **True**
- Rows: 500, unique case_ids: 500, missing: 0, extra: 0

## Summary

- PASS: **416**  ·  PASS_WITH_WARNINGS: **84**  ·  FAIL: **0**
- Failure stages: none (E = evidence, R = reasoning, D = decision)

Most frequent warnings:

- 74 × R: rationale numbers not found in the plan evidence: [#.#]
- 6 × R: rationale numbers not found in the plan evidence: [#.#, #.#]
- 5 × D: #@# looks fundable with # room while # is unallocated (check reques

## Agreement with the worked sample plans

The same agent run on `sample_marketing_requests.csv`, compared field by field with `sample_output.csv`:

| Check | Result |
|---|---|
| cases | 37 |
| allocation_exact | 37/37 |
| unallocated_exact | 37/37 |
| metric_primary_match | 270/270 |
| metric_secondary_match | 270/270 |
| meets_limit_match | 270/270 |
| evidence_ref_recall | 0.997 |
| analyzed_comparison_recall | 2/2 |
| proposed_test_recall | 7/7 |
| creative_rec_recall | 6/7 |

## Evaluator self-test (mutation check)

Copies of real plans were broken on purpose; each mutation must be caught as FAIL.

| Mutation | Cases mutated | Caught |
|---|---|---|
| allocation exceeds caps/budget | 40 | 40/40 |
| funds an ineligible scope | 27 | 27/27 |
| misstated primary metric | 40 | 40/40 |
| cites a report published after as_of | 40 | 40/40 |
| budget does not reconcile | 40 | 40/40 |

## What each verdict checks

- **Evidence**: request cited; every cited ID exists; no record reported after `as_of`; no other case's scopes; funded scopes cited.
- **Reasoning**: every decision-metric row recomputed from raw reports (primary, secondary rate, meets_limit); analyzed comparisons exist, are dated by the cutoff and use recorded arm IDs; priced tests = both arms + one-time fees vs. the post-rollout balance; creative sources exist and predate the cutoff; rationale numbers appear in the plan evidence.
- **Decision**: budget reconciles; eligible client scopes and campaign ads only; scope caps, active ad limits and shared caps respected; every funded cell has settled outcomes and a settled secondary inside the limit; optimality warning if a fundable cell kept room while money stayed unallocated.

## Per-case verdicts

| case_id | Verdict | Evidence / Reasoning / Decision notes |
|---|---|---|
| case_36 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 9 tool steps |
| case_37 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_38 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_41 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [2.69] |
| case_43 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_44 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 9 tool steps |
| case_46 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_47 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.11] |
| case_48 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_49 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_50 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 14 tool steps |
| case_52 | PASS | 17 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 16 tool steps |
| case_54 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_55 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_57 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.07] |
| case_58 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_59 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_60 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [5.56] |
| case_61 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [6.79] |
| case_62 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_63 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_64 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_65 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_67 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.79] |
| case_68 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_70 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_71 | PASS | 18 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 17 tool steps |
| case_72 | PASS | 19 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_73 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_74 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_75 | PASS_WITH_WARNINGS | D: ad_54@scope_1102 looks fundable with $130 room while $130 is unallocated (check request rules/clearances) |
| case_76 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_77 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_78 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 15 tool steps |
| case_80 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_81 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_82 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_83 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_85 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_86 | PASS | 18 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 17 tool steps |
| case_87 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_88 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 14 tool steps |
| case_89 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [9.32] |
| case_90 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_91 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_93 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_94 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [6.16] |
| case_99 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.23] |
| case_100 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_101 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_102 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_103 | PASS_WITH_WARNINGS | D: ad_54@scope_1115 looks fundable with $22 room while $22 is unallocated (check request rules/clearances) |
| case_106 | PASS | 19 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_107 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_109 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_111 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_112 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_113 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_114 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_115 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_116 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [5.82] |
| case_117 | PASS | 19 sources cited; 4 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_118 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_119 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_121 | PASS | 20 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_122 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_123 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [2.68, 6.93] |
| case_124 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_126 | PASS | 18 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 17 tool steps |
| case_127 | PASS | 18 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 17 tool steps |
| case_128 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_129 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_131 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_132 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_133 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.62] |
| case_134 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_135 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_138 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_139 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_140 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_141 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_142 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.84] |
| case_143 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_145 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_147 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_148 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_149 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_150 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_151 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_152 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [2.58] |
| case_153 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_155 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.28] |
| case_156 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_157 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_158 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 9 tool steps |
| case_160 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_161 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_162 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_164 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_165 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_166 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_168 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_169 | PASS | 19 sources cited; 4 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_170 | PASS | 19 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_171 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_172 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_173 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [10.33] |
| case_175 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.79] |
| case_176 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_177 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_178 | PASS | 19 sources cited; 4 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_179 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.32] |
| case_180 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_182 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_183 | PASS | 19 sources cited; 4 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_184 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_188 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_189 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_190 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.34] |
| case_191 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_192 | PASS | 18 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 17 tool steps |
| case_193 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_195 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_196 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_197 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_198 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_199 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_200 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_201 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_202 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.54] |
| case_205 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_207 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_208 | PASS | 19 sources cited; 4 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_209 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_210 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_211 | PASS | 19 sources cited; 4 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_212 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_213 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_214 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_215 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_216 | PASS | 18 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 17 tool steps |
| case_217 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [5.44] |
| case_218 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.7] |
| case_219 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_221 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_222 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_224 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_225 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_226 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_227 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_228 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [5.2] |
| case_229 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_231 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_232 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.35] |
| case_233 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_234 | PASS | 19 sources cited; 4 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_235 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_236 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 15 tool steps |
| case_237 | PASS | 17 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_238 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_240 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.32] |
| case_241 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 15 tool steps |
| case_242 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_243 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_244 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_245 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [165.0, 7.09] |
| case_246 | PASS | 18 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 17 tool steps |
| case_247 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_249 | PASS | 22 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 18 tool steps |
| case_250 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_251 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_253 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_254 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_255 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_256 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_257 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [6.46] |
| case_258 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_260 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_261 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_263 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [8.77] |
| case_264 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_265 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_266 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_267 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_268 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [8.7, 11.6] |
| case_270 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [9.36] |
| case_272 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [5.08] |
| case_273 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [5.36] |
| case_274 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.57] |
| case_275 | PASS | 18 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_276 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_277 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_281 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_282 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [7.09] |
| case_283 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_285 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [5.61] |
| case_287 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.9] |
| case_288 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.3] |
| case_289 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.4] |
| case_290 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_291 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_293 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_294 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [2.75] |
| case_295 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_296 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 9 tool steps |
| case_297 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [14.23] |
| case_298 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_299 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.39] |
| case_300 | PASS | 19 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_302 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_303 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_304 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_305 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 15 tool steps |
| case_306 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.75] |
| case_307 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_308 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_309 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_311 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_312 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_313 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_314 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_315 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_316 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_317 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.16] |
| case_318 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [2.71] |
| case_319 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_320 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_322 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_323 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_325 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.81] |
| case_326 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_327 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_328 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_329 | PASS | 12 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_330 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_331 | PASS | 19 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_332 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_333 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_334 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_335 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [2026.0] |
| case_336 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_337 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_339 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_340 | PASS | 19 sources cited; 4 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_342 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [8.8, 18.64] |
| case_343 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [7.29] |
| case_346 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [7.63] |
| case_347 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_348 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_349 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_350 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_351 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_352 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_353 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_354 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.87] |
| case_355 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_358 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_359 | PASS | 19 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_360 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_361 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.5] |
| case_362 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_364 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.33] |
| case_365 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_366 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_367 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_370 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_371 | PASS | 18 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_372 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_374 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_375 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_376 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [24.5] |
| case_377 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_378 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [2.82] |
| case_379 | PASS | 18 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 17 tool steps |
| case_380 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_382 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.22] |
| case_383 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_384 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_385 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_386 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_387 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.77, 5.29] |
| case_388 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_389 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [2.09] |
| case_390 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_391 | PASS | 18 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 15 tool steps |
| case_392 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_393 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_394 | PASS | 22 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 18 tool steps |
| case_395 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.46] |
| case_396 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_397 | PASS | 18 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 17 tool steps |
| case_398 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 14 tool steps |
| case_399 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [7.23] |
| case_400 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_401 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_402 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_404 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_406 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_407 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_408 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_409 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_411 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_412 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_413 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_414 | PASS | 20 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_415 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_416 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_417 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_418 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_419 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_421 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_422 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_423 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_424 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_425 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_426 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_427 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_429 | PASS | 12 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_430 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_431 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_432 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_433 | PASS | 13 sources cited; 1 metric rows recomputed, 0 mismatches; trace: 15 tool steps |
| case_434 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.07] |
| case_435 | PASS | 18 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 17 tool steps |
| case_436 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_437 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_438 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_440 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_441 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_442 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_443 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_444 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_446 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_447 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [7.22] |
| case_448 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_449 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_450 | PASS | 19 sources cited; 4 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_451 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_452 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.29] |
| case_453 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.78] |
| case_454 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 15 tool steps |
| case_455 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 15 tool steps |
| case_456 | PASS | 18 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 15 tool steps |
| case_457 | PASS | 18 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 15 tool steps |
| case_458 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_459 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 14 tool steps |
| case_460 | PASS | 19 sources cited; 4 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_461 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.59] |
| case_462 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_463 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_464 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_465 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_466 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [252.0] |
| case_467 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_468 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_469 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_470 | PASS | 12 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_471 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [3.73] |
| case_472 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_473 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_474 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_477 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_479 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_480 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_481 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_482 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_483 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_484 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [5.9] |
| case_485 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_486 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_487 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_488 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 14 tool steps |
| case_490 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_491 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.21] |
| case_492 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [2026.0] |
| case_494 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_495 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_497 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_498 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_499 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_500 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_501 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_502 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_503 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_505 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_507 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_510 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_512 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_513 | PASS_WITH_WARNINGS | D: ad_102@scope_1323 looks fundable with $135 room while $135 is unallocated (check request rules/clearances) |
| case_514 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_515 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_516 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_517 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [2.87] |
| case_518 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_519 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_520 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_521 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_522 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_523 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_525 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_526 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_528 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_529 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_531 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_532 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 9 tool steps |
| case_533 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_534 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_535 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_536 | PASS | 18 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 17 tool steps |
| case_537 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_538 | PASS | 19 sources cited; 4 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_539 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_541 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_542 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_543 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_544 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_545 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_546 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_547 | PASS | 19 sources cited; 4 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_548 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_550 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_551 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_552 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_553 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_554 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_555 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_556 | PASS | 16 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_557 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_559 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_561 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_562 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.06] |
| case_565 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_567 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_568 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_569 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 9 tool steps |
| case_570 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_571 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_572 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_573 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_574 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_575 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_576 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_577 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_578 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_579 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 15 tool steps |
| case_580 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_581 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_582 | PASS | 14 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_584 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_585 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_586 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_587 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [2.66] |
| case_588 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 15 tool steps |
| case_589 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_590 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_591 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_592 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_593 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.6] |
| case_595 | PASS | 12 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_596 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_597 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_598 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_599 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_600 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_601 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_602 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_603 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.1, 10.76] |
| case_604 | PASS | 12 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_605 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_606 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_607 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_608 | PASS | 19 sources cited; 4 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_609 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_610 | PASS | 11 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_611 | PASS | 19 sources cited; 4 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_612 | PASS | 18 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 15 tool steps |
| case_613 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_614 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [4.43]; D: ad_23@scope_1373 looks fundable with $19 room while $19 is unallocated (check request rules/clearances) |
| case_617 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_618 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_619 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_620 | PASS | 15 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_621 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_622 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [2026.0] |
| case_624 | PASS | 15 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 11 tool steps |
| case_625 | PASS_WITH_WARNINGS | D: ad_75@scope_1375 looks fundable with $27 room while $27 is unallocated (check request rules/clearances) |
| case_626 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [7.29] |
| case_627 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [6.2] |
| case_628 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_629 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_631 | PASS | 17 sources cited; 3 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_632 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_634 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_635 | PASS | 10 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 10 tool steps |
| case_638 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
| case_639 | PASS | 16 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 13 tool steps |
| case_640 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [2.6] |
| case_641 | PASS_WITH_WARNINGS | R: rationale numbers not found in the plan evidence: [2.33] |
| case_642 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; ad_191@scope_1462 funded on the request's worst-case bound 2.00%; trace: 12 tool steps |
| case_643 | PASS | 13 sources cited; 2 metric rows recomputed, 0 mismatches; trace: 12 tool steps |
