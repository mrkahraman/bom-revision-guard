# Research provenance and limitations

## Source of design

Design derives from the user-controlled R01 v1.0 research archive (`PROTOKOL.md`, `ARASTIRMA_RAPORU.md`, `deney.py`, the synthetic `test.csv`), dated 29 November 2026. **No original R01 files are included in this standalone repository.** Test pairs are newly authored synthetic examples.

The question is whether a learned name-similarity step adds value after safety checks for revision, diameter, and unit. The original R01 comparison explicitly excluded catalog search, automatic ordering and manufacturing approvals.

## Original R01 finding (historical, not measured here)

- R01 test data: 96 synthetic BOM/offer pairs from six held-out synthetic families.
- Correct suggestions among 42 true matches: A (simple rules) 12; B (learned text comparison) 6.
- Incorrect suggestions among 54 different/missing cases: 0 in each arm.
- Missing-field cases held: 12/12 in each arm.
- Measured human review time: **not available**.
- Historical timing and memory values were recorded in another compute environment, **not this Windows reproduction**.

The original report did not establish customer demand, production safety, a real-world reduction in buyer review time, or success on licensed industrial data. It explicitly retained A as baseline and did not advance B to pilot candidate.

## Intentional divergence from the original A script

The original A script expects full, nonempty descriptions in its generated dataset. This independent sample adds safeguards: a missing/unsupported description returns `HOLD` even if both codes match, and equal codes with **conflicting descriptions** return `REVIEW` rather than a match candidate. These affect edge cases outside the original synthetic dataset; normal valid R01 rows retain the same decisions. The new JSON report adds explanatory reasons and always sets `human_approval_required: true`.

## Future research (not implemented)

1. Run the existing R01 experiment reproducibly on the MSI with pinned dependencies, recording baseline accuracy separately from CPU/GPU metrics.
2. Obtain authorized, real BOM + offer + human correction + final decision examples, with rights and redaction review.
3. Measure human review time separately from waiting for external clarification.
4. Only then consider semantic matching as an optional research component with independent validation.

## Additional v0.3 experimental mode

BOM-02 adds opt-in exact nominal diameter comparison with explicit `mm`, `cm`, and `m` units. The default v0.2 text comparison and all original R01 results remain unchanged; a normalized equality is not tolerance approval. No real supplier data, independent engineering adjudication, measurement uncertainty, or production fitness evidence was added. See [BOM-02 decision record](BOM02_UNITS_EXPERIMENT.md).

## v0.4 — tolerance data is not inspection evidence

The optional `explicit-tolerance` screening mode compares the complete *stated supplier interval* against the *stated requested interval*, only when nominal diameters and other gates match. New tolerance examples are synthetic. Neither industrial sourcing data nor measurement uncertainty inputs, conforming drawings, functional fits, GPS specification operators, statistical evidence or measured workpiece records have been validated. A `MATCH_CANDIDATE` is **never** a certificate of conformity. See [BOM-03 experimental record](BOM03_TOLERANCE_EXPERIMENT.md).
