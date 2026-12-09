# BOM-03 — Nominal diameter and stated tolerance-range screening

## Research question and scope

Given **one preselected** BOM line and **one preselected** supplier quotation line, can an offline, explainable program check whether the supplier's **stated nominal diameter** and **stated permissible diameter interval** satisfy a simplified drawing requirement, without declaring any real part conforming?

**Scope:** Only bilateral lower/upper numeric deviations from a nominal *diameter*, supplied explicitly on both sides, using `mm`, `cm`, or `m`. We compare *two stated specifications*, not measurements. The original BOM and supplier files, actual workpieces, measurement uncertainty, general tolerances, material, surface texture, ISO tolerance classes, and fit/assembly suitability are **not evaluated**.

## Key engineering distinction

- **Nominal equality:** 20 mm, 2 cm and 0.020 m denote the same nominal length.
- **Specified range:** `nominal + lower deviation` to `nominal + upper deviation` (inclusive).
- **Range containment:** The entire supplier-quoted range must fit within the requested BOM range.
- **Actual product conformance:** Cannot be established from two quoted specification intervals. Requires relevant drawings, material/functional context, inspection, a measurement model and uncertainty-aware decision rules.

For example, requested **20.00 mm +0.10 / -0.10** implies `[19.90, 20.10] mm`.

| Stated supplier diameter and deviations | Converted range (mm) | Screening result* |
| --- | --- | --- |
| 20.00 ±0.05 mm | [19.95, 20.05] | `MATCH_CANDIDATE` |
| 20.00 +0.02 / -0.01 mm | [19.99, 20.02] | `MATCH_CANDIDATE` |
| 0.020 m ±0.00005 m | [19.95, 20.05] | `MATCH_CANDIDATE` |
| 20.00 ±0.20 mm | [19.80, 20.20] | `REJECT` (stated range outside) |
| 20.00 mm, tolerance not supplied | Unknown | `HOLD` |
| 20.05 mm -0.05/+0.00 (inside requested limits) | [20.00, 20.05] | `REJECT` (nominal diameter differs) |

*These rows assume compatible revision, order units, part codes, and descriptions. `MATCH_CANDIDATE` is only a recommendation for human review, never a technical release or purchase authorization. In this conservative **demonstration**, nominal equality is required even if tolerance intervals overlap or nest; this is a project rule rather than a universal engineering standard.

## Input schema

The new optional `--diameter-policy explicit-tolerance` needs every field already required by v0.3 `explicit-length` plus **four new required CSV columns**:

| CSV column | Meaning | Example |
| --- | --- | --- |
| `bom_lower_deviation` | Lower signed size deviation from the BOM nominal diameter, **in `bom_diameter_unit`** | `-0.10` |
| `bom_upper_deviation` | Upper signed deviation in the same unit | `+0.10` |
| `offer_lower_deviation` | Lower signed deviation from the offered nominal diameter, **in `offer_diameter_unit`** | `-0.05` |
| `offer_upper_deviation` | Upper signed deviation in that unit | `+0.05` |

**Do not place drawing syntax like `±0.1`, `20+0.1/-0.1`, or a unit inside these fields.** Separate the values explicitly, after engineering review. Both lower/upper values are required, even if they are `0`. No assumptions for blank values, missing units, or `±` notation are made.

Signed decimal syntax accepts an optional ASCII `+`/`-`, digits, and optionally a dot plus digits. There is a 40-character limit. Comma decimals, exponents, NaN, infinity, Unicode minus, units in number fields, and malformed/inverted/non-positive ranges cause `HOLD`. A missing **column** rejects the entire CSV input.

The `bom_unit` and `offer_unit` columns continue to mean **order/quantity unit** (`ea`, `box`); they are never read as length units. All numerical conversions use Python `Decimal`, never binary floating point.

## Decision algorithm

1. Reject missing input columns or unsupported policy values; do not produce a normal report.
2. If the revision, diameter or order-unit fields are blank, return `HOLD` with reason codes.
3. Normalize both positive nominal sizes into millimetres. If a length unit is missing/unsupported or a nominal value is invalid, return `HOLD`.
4. In `explicit-tolerance` only, parse four signed deviations and compute both bounds in millimetres. A blank/invalid deviation or a range with `lower <= 0` or `lower > upper` returns `HOLD`.
5. If revisions, nominal diameters or order units differ, return `REJECT`. If the **supplier** lower bound is below the **requested** lower bound, add `TOLERANCE_LOWER_LIMIT_OUTSIDE`. If the supplier upper bound is above the requested upper bound, add `TOLERANCE_UPPER_LIMIT_OUTSIDE` and return `REJECT`.
6. If dimensional fields pass, apply the existing part-code policy and description checks. `--code-policy require-both-codes` remains independently optional.
7. Every pair-level result includes `human_approval_required: true`. The report has `purchase_authorized: false`, and does not print original descriptions or dimensions. **Row IDs still appear and can be sensitive.**

**Failure ordering:** As with v0.3, incomplete technical evidence yields `HOLD` before some known mismatches. Output reason codes do not promise an exhaustive list of every difference if an earlier gate blocks processing.

## Usage — disposable/synthetic data only

```powershell
python -B -m unittest discover -s tests -v
python -B bom_revision_guard.py --input examples/tolerance_pairs.csv --diameter-policy explicit-tolerance
python -B bom_revision_guard.py --input examples/tolerance_pairs.csv --diameter-policy explicit-tolerance --code-policy require-both-codes
```

The 22 newly authored synthetic pairs produce:

| Code policy | Candidate | Reject | Hold | Review |
| --- | ---: | ---: | ---: | ---: |
| `description-fallback` | 7 | 9 | 5 | 1 |
| `require-both-codes` | 6 | 9 | 5 | 2 |

The additional review is the intentionally missing part code on `TOL-16`. These counts are **not** field performance or defect-rate estimates.

## Verification and provenance

- Development followed a test-first loop: the new tests failed against v0.3 because `explicit-tolerance` did not exist.
- 69 prior tests remain green; 35 new tests cover interval boundaries, full containment, mixed units, unilateral and asymmetric deviations, missing data, malformed values, reversed limits, nominal mismatch, policy composition, CLI and synthetic sample integrity: **104 tests** pass in the isolated development environment.
- Against **private R01** synthetic data, v0.3 and v0.4 produced identical decisions and reason codes for 192 development rows and 96 test rows under two code policies: **576/576 comparisons**. That research archive is **not** included in this standalone repository.
- The original eight-line demo and 13-line diameter-unit demo remain unchanged under both code policies.
- The v0.4 review package subsequently passed 104 automated tests on the owner's Windows MSI, and its Gitleaks scan found no matches. This is not evidence of industrial suitability or a guarantee of the absence of sensitive content.

## Non-goals and standardization boundary

This is a simplified educational **quotation-specification screening** demonstration, not implementation or certification against a GPS standard. For real engineering, linear size specification involves more than a pair of numbers, and actual conformance assessment must account for measurement and uncertainty. Official background references:

- [ISO 14405-1:2025 — Geometrical product specifications, dimensional tolerancing of linear sizes (scope overview)](https://www.iso.org/standard/14405-1)
- [ISO 14253-1:2017 — Decision rules for verifying conformance with measurement uncertainty (scope overview)](https://www.iso.org/standard/70137.html)

These standards were **not** implemented or reproduced; only their openly available scope descriptions were consulted. Using this tool for technical release, acceptance, procurement decisions or production is outside its validated purpose.
