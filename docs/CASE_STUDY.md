# Engineering case study — BOM and supplier-quotation validation

## Problem and scope

Matching a requested engineering part to a supplier's offer can fail silently when technical revision, diameter, or unit information is missing or contradictory. A superficially similar product description is not sufficient evidence of part identity. This **offline, read-only** demonstration evaluates one **preselected** BOM/offer pair at a time; it does not search catalogs or approve orders.

## Origin: a synthetic baseline-versus-model experiment

A separate private R01 v1.0 research experiment (29 November 2026) compared a rule-based baseline (A) with a learned description-similarity method (B), holding revision, diameter, unit, and part-code gates constant. All records and reference labels were **synthetically generated**; there were no real supplier records or independently adjudicated industrial cases.

On 96 synthetic test pairs, including 42 intended matches, the baseline suggested 12 intended matches and the learned method suggested 6. Neither made an incorrect match recommendation among the other 54 different/incomplete pairs in that limited test. This is **not** evidence that either method has a zero-error rate in the field. The learned method did not meet the experiment's predefined improvement criterion, so the baseline was retained for further investigation.

Those numbers belong to the **historical R01 experiment**, not to this standalone package. They are reported for design provenance, not as this program's measured industrial accuracy. The original experiment and data are not included here.

## The standalone implementation

The public reference implementation deliberately avoids model dependencies and retains explicit, inspectable rules:

1. Missing revision, diameter, or unit on either side returns `HOLD`.
2. A contradiction in any of those fields returns `REJECT`.
3. Two nonempty but conflicting part codes return `REJECT`.
4. Equal part codes and equal normalized descriptions may return `MATCH_CANDIDATE`; equal codes with conflicting descriptions return `REVIEW`.
5. Where a part code is missing, equal normalized descriptions can still yield a **candidate**; uncertain descriptions return `REVIEW`. This conservative-*sounding* label is **not** a guarantee of correct identity: different parts can share identical descriptions.
6. Missing or unsupported descriptions return `HOLD`.

Every result sets `human_approval_required: true`, and the CLI reports `purchase_authorized: false`. Input is CSV; output is an explanation-oriented JSON report without raw supplier descriptions or prices. **Identifiers are included**, so reports on real data must remain private.

## Validation and findings

- `python -B -m unittest discover -s tests -v` covers defined decision paths, malformed/duplicate CSV data, and the requirement for human approval.
- An eight-pair synthetic example produces 3 `MATCH_CANDIDATE`, 3 `REJECT`, 1 `HOLD`, and 1 `REVIEW`.
- During private development, decision states were compared with the historical rule baseline across 192 synthetic development and 96 synthetic test pairs. No decision-state differences were observed on those 288 pairs. This comparison does not imply equivalence for all possible inputs: new edge-case safeguards intentionally go beyond the original baseline.

## Limitations and future work

In default `legacy-text` mode, string comparisons can reject different representations of the same nominal value (`20` versus `20.0`). Optional `explicit-length` and `explicit-tolerance` modes convert only declared length units (`mm`, `cm`, `m`). Quantity/order units such as `ea` and `EA` are not converted. Description normalization is English/ASCII-oriented and lacks Unicode, material-grade, standard, manufacturer, and tolerancing semantics. A matching code can still require certificate or manufacturer verification. Dataset families share synthetic patterns, and there is no evidence of buyer time savings, customer demand, or production fitness.

Before any industrial pilot, obtain authorized source BOMs and offers, record independent expert corrections and final decisions, and assess critical false recommendations and active review time separately from supplier waiting time. An optional AI matcher would need an independent comparison against this rule baseline—not just plausible-looking output.

## Engineering lesson

A more complex AI model is not necessarily a better solution. Keep verifiable constraints, report unknowns, preserve the human decision boundary, and distinguish real evidence from synthetic demonstrations. AI-assisted prototyping informed this work; the code and its tests are offered for independent scrutiny, not as a claimed industrial certification.

## BOM-02 update: explicit nominal lengths (v0.3 experiment)

The optional `explicit-length` path requires physical length units (`mm`, `cm`, or `m`) in new, separate columns and uses exact `Decimal` conversion into millimetres. This does not change the default legacy text behavior or the R01 historical results. It does **not** implement tolerances, supplier certification, or automatic acceptance; malformed or unknown unit information is held for review. See [BOM-02 research decision](BOM02_UNITS_EXPERIMENT.md).

## Experimental continuation (BOM-03, v0.4)

[Nominal diameter and tolerance-interval specification screening](BOM03_TOLERANCE_EXPERIMENT.md) adds an opt-in comparison of stated supplier and BOM size ranges. This tests explicit requirements and preserves human review; it does not prove a measured part conforms. Historical R01 A/B metrics above are unrelated to the new tolerance sample and are not recalculated here.
