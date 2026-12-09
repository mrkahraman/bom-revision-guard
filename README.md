# BOM Revision Guard

An **offline, read-only** Python educational reference implementation for checking **one preselected BOM line against one supplier offer line**. It was designed from real engineering research questions about revision safety and human-in-the-loop validation; the included dataset is entirely **synthetic**.

> **Not a procurement approval tool.** `MATCH_CANDIDATE` is a recommendation for human review, never permission to purchase, manufacture, or release a part.

## Experimental tolerance interval screening (BOM-03, v0.4)

The **opt-in** `--diameter-policy explicit-tolerance` checks **specified ranges**, not actual measurements: it requires explicit length units and both signed lower/upper deviations for the BOM and offer. It uses exact `Decimal` conversions in `mm`, `cm`, and `m`, and checks that the supplier's stated entire interval lies within the BOM interval, **while also requiring equal nominal diameters**. Missing/invalid tolerance data yields `HOLD`; stated tolerance bounds outside the requested interval yield `REJECT`.

Four additional CSV columns are required only for this mode: `bom_lower_deviation`, `bom_upper_deviation`, `offer_lower_deviation`, `offer_upper_deviation`. Their values are **signed deviations from the respective nominal diameter in that side's declared length unit**, not absolute lower/upper dimensions; do not pass `±` or unit symbols in the cells. Ordering units (`ea`, `box`) remain separate. Existing default `legacy-text` and optional `explicit-length` modes are unchanged.

```powershell
python -B bom_revision_guard.py --input examples/tolerance_pairs.csv --diameter-policy explicit-tolerance
python -B bom_revision_guard.py --input examples/tolerance_pairs.csv --diameter-policy explicit-tolerance --code-policy require-both-codes
```

The 22 **synthetic** examples produce `7 MATCH_CANDIDATE`, `9 REJECT`, `5 HOLD`, `1 REVIEW` with the default code policy; requiring both part codes changes those counts to `6, 9, 5, 2`. The computation is **not** ISO/GPS certification, dimensional inspection, conformance measurement, an actual-part release, or procurement approval. The supplementary limitations and worked cases are in [BOM-03 experiment](docs/BOM03_TOLERANCE_EXPERIMENT.md).

## Experimental dimensional verification (v0.3)

The **BOM-02** extension introduces an **opt-in** `explicit-length` mode to distinguish a diameter's numeric value from its physical unit. Lengths are normalized exactly with `Decimal` using only the explicitly supplied `mm`, `cm`, and `m` units. Order units (`ea`, `box`) remain a **separate** field and are not converted.

The default is `legacy-text`—the **same v0.2 string behavior**, with no extra columns required. For explicit length checking the CSV must additionally provide `bom_diameter_unit` and `offer_diameter_unit`; missing or unsupported values are held for human input, not guessed.

```powershell
python -B bom_revision_guard.py --input examples/diameter_units_pairs.csv --diameter-policy explicit-length
python -B bom_revision_guard.py --input examples/diameter_units_pairs.csv --diameter-policy explicit-length --code-policy require-both-codes
```

On 13 **new synthetic examples**, the first command returns 5 `MATCH_CANDIDATE`, 4 `REJECT`, 3 `HOLD`, 1 `REVIEW`; the second returns 4, 4, 3, 2 respectively. Exact nominal equality is **not tolerancing or part acceptance**. The allowed numeric syntax is deliberately limited to positive plain decimals (no unit text, comma, sign, or exponent). Invalid numbers or units return `HOLD`.

See [BOM-02 engineering experiment](docs/BOM02_UNITS_EXPERIMENT.md).

## Experimental part-code policy comparison (BOM-01, introduced in v0.2)

This implementation includes an **optional** `require-both-codes` policy that sends a pair to `REVIEW` when either part code is missing, even if descriptions match. The default **remains** `description-fallback`, preserving the published v0.1 behavior. All changes are local and do not authorize any purchase.

```powershell
python -B bom_revision_guard.py --input examples/synthetic_pairs.csv
python -B bom_revision_guard.py --input examples/synthetic_pairs.csv --code-policy require-both-codes
```

On the eight synthetic demonstration pairs, default yields `3 MATCH_CANDIDATE`, `3 REJECT`, `1 HOLD`, `1 REVIEW`; strict yields `1 MATCH_CANDIDATE`, `3 REJECT`, `1 HOLD`, `3 REVIEW`.

See [BOM-01 experiment notes](docs/BOM01_POLICY_EXPERIMENT.md). The strict rule has **not** been proven to reduce industrial errors: it reduces automatic suggestions and increases review load on the existing synthetic dataset.

## Decision flow

1. Missing revision, diameter, or unit -> `HOLD`.
2. Unequal revision, quantity unit, or diameter -> `REJECT` **after the selected diameter policy has validated the input**; `legacy-text` compares diameter strings while `explicit-length` compares normalized lengths in millimetres.
3. When both codes exist: differing codes -> `REJECT`; equal codes with **matching normalized descriptions** -> `MATCH_CANDIDATE`; equal codes with conflicting descriptions -> `REVIEW`.
4. When at least one code is missing, the default `description-fallback` policy can return `MATCH_CANDIDATE` for matching normalized descriptions, while `require-both-codes` instead requires `REVIEW`. Uncertain descriptions also require `REVIEW`.
5. Missing or unsupported descriptions -> `HOLD` (extra conservative safeguard in this standalone reference implementation).

The rules preserve the **R01 baseline A** on the original R01 synthetic dataset. They are **not** a supplier or part certification process. This sample intentionally makes no attempt at free-text semantic matching, catalog search, currency comparison, or order placement.

## Run (Python 3.10+)

No third-party packages, network, GPU, or AI accounts are required.

```powershell
python -B -m unittest discover -s tests -v
python -B bom_revision_guard.py --input examples/synthetic_pairs.csv
```

Expected counts for the default policy: `3 MATCH_CANDIDATE`, `3 REJECT`, `1 HOLD`, `1 REVIEW`. Output is JSON on stdout, contains the selected policy, IDs, decisions and reasons, but not the original descriptions. No file is written.

## Original research and evidence

The scope and rules are based on the private **R01 v1.0 BOM/offer comparison research** (29 November 2026). Its synthetic 96-pair holdout reported 12 correct recommendations by baseline A versus 6 by learned B, with zero wrong recommendations in that synthetic sample. The learned alternative did **not** meet its predefined gain threshold. The original timing numbers were obtained outside the user's Windows MSI environment; they have **not** been reproduced by this demo.

See the [engineering case study](docs/CASE_STUDY.md) and [research provenance and limitations](docs/RESEARCH_AND_LIMITATIONS.md) for what the evidence does—and does not—demonstrate.

## Safety

- Input can include supplier data. **Do not publish your private CSV or raw reports.** This project contains only synthetic examples.
- Under default `legacy-text`, formatting alone can cause mismatches (`20` vs `20.0`, `ea` vs `EA`). Opt-in `explicit-length` converts only explicitly declared **length units** (`mm`, `cm`, `m`); it does not convert quantity/order units or apply measurement tolerances.
- Unicode descriptions outside `[a-z0-9]` may require human review. The normalizer is not industrial multilingual matching.
- This project does not independently verify material specifications, certificates, supplier ownership, or actual purchasing decisions.
- Run only on data you own or may lawfully process.

## Status and rights

This v0.4 version is an **experimental educational reference implementation**, **not a validated industrial product**. The MIT license applies only to the files in this repository. It does **not** license or disclose the original R01 research archive, private Work OS code/history, supplier data, or other private projects. Neither the software nor its output authorizes procurement or technical release.
