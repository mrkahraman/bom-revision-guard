# BOM-02 — Engineering Units and Nominal Diameter Comparison

## Research question

Can we distinguish **text formatting differences** from **real physical diameter differences** without guessing an unknown unit, introducing tolerances, or confusing an order quantity with a length?

This is an experimental continuation of an educational reference project. It is not a technical release, tolerance-conformance, or procurement approval engine.

## Reference baseline

The published v0.1, and the v0.2 policy experiment, compare `bom_diameter` and `offer_diameter` as **strings**. Consequently, `20` versus `20.0` yields `REJECT` even when those text values could represent equal lengths. The pre-change baseline was reproduced on Windows by the repository owner using five synthetic cases.

## Two independent concepts

- `bom_unit` and `offer_unit` are **order/quantity units** such as `ea` and `box`. They are *not* length units. This version deliberately retains strict string comparison for these fields.
- `bom_diameter_unit` and `offer_diameter_unit` are **new, explicitly supplied length units**. Only `mm`, `cm`, and `m` are supported. No unit is inferred from context.

The `--diameter-policy legacy-text` default preserves the old string comparison and requires no new columns. `--diameter-policy explicit-length` requires both length-unit columns and computes **exact decimal length equality** in millimetres using Python's `Decimal` type. `--code-policy require-both-codes` can be used independently.

## Decision table and acceptance criteria

| Condition in `explicit-length` mode | Expected result |
| --- | --- |
| `20 mm` vs `20.0 mm`, identical other fields | `MATCH_CANDIDATE` |
| `20 mm` vs `0.020 m`, identical other fields | `MATCH_CANDIDATE` |
| `20 mm` vs `2 cm`, identical other fields | `MATCH_CANDIDATE` |
| `20 mm` vs `22 mm` | `REJECT` (`DIAMETER_MISMATCH`) |
| `20 mm` vs `20 cm` | `REJECT` (`DIAMETER_MISMATCH`) |
| Equal length but `ea` vs `box` order units | `REJECT` (`UNIT_MISMATCH`) |
| Missing length-unit value | `HOLD` (`..._DIAMETER_UNIT_MISSING`) |
| Unsupported length unit (e.g. `inch`) | `HOLD` (`..._DIAMETER_UNIT_UNSUPPORTED`) |
| Embedded unit, comma decimal, negative/zero, NaN or exponent | `HOLD` (`..._DIAMETER_INVALID`) |
| A required length-unit CSV **column** is absent | Input rejected; no report produced |

A missing or invalid measurement takes precedence over a contradictory field in this experimental implementation: do not infer safety from an incomplete input. When two numeric lengths are valid and unequal, `DIAMETER_MISMATCH` is returned. A normalized *nominal* match is **not** a tolerance check or dimensional conformance assessment.

## Synthetic check outcomes

13 newly authored example pairs yield the following counts:

| Policy combination | MATCH_CANDIDATE | REJECT | HOLD | REVIEW |
| --- | ---: | ---: | ---: | ---: |
| Explicit length + description fallback | 5 | 4 | 3 | 1 |
| Explicit length + require both part codes | 4 | 4 | 3 | 2 |

These are synthetic, deliberately selected examples with no independent industrial labels, not an estimate of defect rates.

## Regression and verification evidence

- The original 42 v0.2 tests and 27 new BOM-02 tests pass in an isolated test environment (69 total).
- Legacy default on the original eight-row sample remains 3 match candidates / 3 rejects / 1 hold / 1 review.
- Optional strict code policy remains 1 match candidate / 3 rejects / 1 hold / 3 reviews on that sample.
- An offline comparison against **R01's private synthetic archive**, without including it in this repository, found identical v0.2 and v0.3 decisions in both code policies across 192 development rows and 96 test rows: **576 of 576 paired decision comparisons matched**. This verifies regression consistency on that archive, not general equivalence.
- The v0.3 review package subsequently passed 69 automated tests on the owner's Windows MSI, and its Gitleaks scan found no matches. These checks do not prove industrial suitability or the absence of all sensitive information.

## Trust, scope, limitations

- Only positive plain decimal input (digits, optional dot and fractional digits) up to 40 characters is accepted. `1e3`, `+20`, `20,0`, `0`, `-20` and inline units are deliberately rejected as invalid; unsupported or missing measurement data returns `HOLD`.
- Unit names are case-sensitive and exact: `mm`, `cm`, `m`; no implicit aliases, inch conversion or material-specific dimension rules.
- No tolerance, accuracy of measurement, uncertainty, geometric fit, standard, material grade, certification, or manufacturer verification is performed.
- This project compares **already paired** BOM and supplier quote rows; it does not search for matching parts.
- Result reports omit descriptions but contain row identifiers. Real supplier input and reports must be kept private until independently reviewed.
- `MATCH_CANDIDATE` is only a human-review recommendation; every decision sets `human_approval_required = true`, and top-level `purchase_authorized = false`.
- This candidate was not pushed to any remote or integrated into private Work OS.

## What the experiment teaches

Dimensional meaning belongs to an explicitly defined data model, not to an arbitrary string. A valid number with an unknown unit is still insufficient information. Before implementing tolerance logic or automatic part acceptance, obtain authorized real cases, agreed measurement specifications, and independent engineering adjudication.
