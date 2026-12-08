# BOM Revision Guard

A small, **offline, read-only** Python reference implementation for checking **one preselected BOM line against one supplier offer line**. It was designed from real engineering research questions about revision safety and human-in-the-loop validation; the included dataset is entirely **synthetic**.

> **Not a procurement approval tool.** `MATCH_CANDIDATE` is a recommendation for human review, never permission to purchase, manufacture, or release a part.

## Decision flow

1. Missing revision, diameter, or unit -> `HOLD`.
2. Any unequal revision, diameter, or unit -> `REJECT`.
3. When both codes exist: differing codes -> `REJECT`; equal codes with **matching normalized descriptions** -> `MATCH_CANDIDATE`; equal codes with conflicting descriptions -> `REVIEW`.
4. When at least one code is missing, identical descriptions after simple lowercase ASCII normalization -> `MATCH_CANDIDATE`; uncertain descriptions -> `REVIEW`.
5. Missing or unsupported descriptions -> `HOLD` (extra conservative safeguard in this standalone reference implementation).

The rules preserve the **R01 baseline A** on the original R01 synthetic dataset. They are **not** a supplier or part certification process. This sample intentionally makes no attempt at free-text semantic matching, catalog search, currency comparison, or order placement.

## Run (Python 3.10+)

No third-party packages, network, GPU, or AI accounts are required.

```powershell
python -B -m unittest discover -s tests -v
python -B bom_revision_guard.py --input examples/synthetic_pairs.csv
```

Expected example counts: `3 MATCH_CANDIDATE`, `3 REJECT`, `1 HOLD`, `1 REVIEW`. Output is JSON on stdout and contains IDs, decisions and reasons, not the original descriptions. No file is written.

## Original research and evidence

The scope and rules are based on the private **R01 v1.0 BOM/offer comparison research** (29 November 2026). Its synthetic 96-pair holdout reported 12 correct recommendations by baseline A versus 6 by learned B, with zero wrong recommendations in that synthetic sample. The learned alternative did **not** meet its predefined gain threshold. The original timing numbers were obtained outside the user's Windows MSI environment; they have **not** been reproduced by this demo.

See the [engineering case study](docs/CASE_STUDY.md) and [research provenance and limitations](docs/RESEARCH_AND_LIMITATIONS.md) for what the evidence does—and does not—demonstrate.

## Safety

- Input can include supplier data. **Do not publish your private CSV or raw reports.** This project contains only synthetic examples.
- Conservative mismatches can occur due to formatting (e.g. `20` vs `20.0` or `ea` vs `EA`). Units are **not converted**.
- Unicode descriptions outside `[a-z0-9]` may require human review. The normalizer is not industrial multilingual matching.
- This project does not independently verify material specifications, certificates, supplier ownership, or actual purchasing decisions.
- Run only on data you own or may lawfully process.

## Status and rights

This standalone repository is an **educational public reference implementation**, **not a validated industrial product**. The MIT license applies only to the files in this repository. It does **not** license or disclose the original R01 research archive, private Work OS code/history, supplier data, or other private projects. Neither the software nor its output authorizes procurement or technical release.
