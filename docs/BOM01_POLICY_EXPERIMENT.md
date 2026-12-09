# BOM-01 — Missing Part Code Policy: pre-registered trade-off check

## Research question

When one or both part codes are absent, should exactly matching normalized descriptions be enough for a `MATCH_CANDIDATE`? No real supplier or purchase data is used here.

## Hypotheses

- **Baseline (`description-fallback`)**: Allow a `MATCH_CANDIDATE` when part codes are missing but technical fields and normalized descriptions agree. This preserves published v0.1 behavior.
- **Proposed (`require-both-codes`)**: If either part code is missing, return `REVIEW` (with `PART_CODE_MISSING`), even for matching descriptions. Missing description still returns `HOLD`; contradicted technical fields still return `REJECT`.

The purpose is to measure the **trade-off between match candidate coverage and human review workload**. No real-world safety benefit is established by being more restrictive.

## Synthetic example: eight authored pairs

| Metric | Baseline | Require both codes |
| --- | ---: | ---: |
| MATCH_CANDIDATE | 3 | 1 |
| REJECT | 3 | 3 |
| HOLD | 1 | 1 |
| REVIEW | 1 | 3 |

`DEMO-05` and `DEMO-08` change from `MATCH_CANDIDATE` to `REVIEW`; `DEMO-06` remains `REVIEW` but gets an additional missing-code reason. There are no independent ground-truth labels in this eight-pair demonstration.

## Historical R01 synthetic data reused as retrospective check

The archived **private R01 v1.0** dataset was used for local evaluation only. Its CSV files and individual part identities **are not included in this repository**. These aggregate results derive from pre-existing synthetic labels and are not an untouched holdout or industrial validation.

| R01 test metric (96 synthetic pairs) | Baseline | Require both codes |
| --- | ---: | ---: |
| True matches suggested (42 labelled MATCH) | 12 | 6 |
| Incorrect matches suggested (54 DIFFERENT/MISSING) | 0 | 0 |
| REVIEW | 48 | 54 |
| HOLD | 12 | 12 |
| REJECT | 24 | 24 |

On the 192-pair synthetic development set, the baseline suggested 24 labelled matches and strict suggested 12; neither suggested any labelled nonmatches. This is **not** proof that strict policy is safer. Review counts are not measured human workload or time.

## Decision

Do **not** silently change the published default. Keep the legacy baseline and add the strict alternative as a clearly named **opt-in experimental policy**. Both policies always require human approval; `purchase_authorized` is always false.

## What would justify a different default?

Obtain legally shareable, expert-labelled real BOM/quotation cases with an original row, corrected technical identity and final adjudication. Before seeing outcomes, agree on the cost of a **wrong match candidate** versus extra manual review and design a blinded evaluation. Also record review durations, not just case counts. Reassess the policy only after the new evidence is independently reviewed.

## Safety and limitations

- A matching part code and normalized description do not prove physical equivalence or industrial fitness.
- Codes can be context-specific; a blank supplier code is not inherently a defective quotation.
- This checker does not normalize measurement units, validate tolerances, verify supplier identity, or make orders.
- Review and hold statuses are **workflow suggestions**, not legal or procurement decisions.
- No GitHub publication, network request, model inference, or production Work OS integration is performed by this package.

## Historical experiment scope note

BOM-01's table evaluated the then-current string-based diameter comparison. A separate, opt-in BOM-02 dimensional experiment now exists in the **v0.3 experiment**. It does not retroactively change the historical BOM-01 measurements.
