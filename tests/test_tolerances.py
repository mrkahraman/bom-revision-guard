"""BOM-03: nominal-diameter tolerance window containment, synthetic cases only.

These tests make no claim of industrial conformity or actual part acceptance.
"""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from bom_revision_guard import decision, inspect_csv

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "tolerance_pairs.csv"


def sample(**changes: str) -> dict[str, str]:
    row = {
        "id": "TOL-TEST", "bom_name": "shaft coupling steel", "bom_code": "COUP-200",
        "bom_rev": "B", "bom_diameter": "20", "bom_unit": "ea",
        "offer_name": "shaft coupling steel", "offer_code": "COUP-200",
        "offer_rev": "B", "offer_diameter": "20", "offer_unit": "ea",
        "bom_diameter_unit": "mm", "offer_diameter_unit": "mm",
        "bom_lower_deviation": "-0.10", "bom_upper_deviation": "+0.10",
        "offer_lower_deviation": "-0.10", "offer_upper_deviation": "+0.10",
    }
    row.update(changes)
    return row


def evaluated(**changes: str) -> dict[str, object]:
    return decision(sample(**changes), diameter_policy="explicit-tolerance")


class ToleranceDecisionTests(unittest.TestCase):
    def test_equal_specified_ranges_are_candidates(self):
        self.assertEqual(evaluated()["status"], "MATCH_CANDIDATE")

    def test_narrower_supplier_interval_is_candidate(self):
        r = evaluated(offer_lower_deviation="-0.05", offer_upper_deviation="0.05")
        self.assertEqual(r["status"], "MATCH_CANDIDATE")

    def test_asymmetric_supplier_interval_within(self):
        self.assertEqual(evaluated(offer_lower_deviation="-0.01", offer_upper_deviation="+0.02")["status"], "MATCH_CANDIDATE")

    def test_supplier_range_mixed_metre_units(self):
        r = evaluated(offer_diameter="0.020", offer_diameter_unit="m",
                      offer_lower_deviation="-0.00005", offer_upper_deviation="+0.00005")
        self.assertEqual(r["status"], "MATCH_CANDIDATE")

    def test_supplier_range_mixed_centimetre_units(self):
        r = evaluated(offer_diameter="2", offer_diameter_unit="cm",
                      offer_lower_deviation="-0.005", offer_upper_deviation="+0.005")
        self.assertEqual(r["status"], "MATCH_CANDIDATE")

    def test_exact_boundary_inclusion(self):
        self.assertEqual(evaluated(offer_lower_deviation="-0.10", offer_upper_deviation="+0.10")["status"], "MATCH_CANDIDATE")

    def test_supplier_wider_both_ends_rejected(self):
        r = evaluated(offer_lower_deviation="-0.20", offer_upper_deviation="+0.20")
        self.assertEqual(r["status"], "REJECT")
        self.assertEqual(set(r["reason_codes"]), {"TOLERANCE_LOWER_LIMIT_OUTSIDE", "TOLERANCE_UPPER_LIMIT_OUTSIDE"})

    def test_supplier_lower_limit_outside_rejected(self):
        r = evaluated(offer_lower_deviation="-0.11", offer_upper_deviation="+0.01")
        self.assertEqual(r["reason_codes"], ["TOLERANCE_LOWER_LIMIT_OUTSIDE"])

    def test_supplier_upper_limit_outside_rejected(self):
        r = evaluated(offer_lower_deviation="-0.02", offer_upper_deviation="+0.101")
        self.assertEqual(r["reason_codes"], ["TOLERANCE_UPPER_LIMIT_OUTSIDE"])

    def test_partial_overlap_not_accepted(self):
        self.assertEqual(evaluated(offer_lower_deviation="+0.05", offer_upper_deviation="+0.20")["status"], "REJECT")

    def test_no_overlap_rejected(self):
        self.assertEqual(evaluated(offer_lower_deviation="+0.20", offer_upper_deviation="+0.25")["status"], "REJECT")

    def test_mismatching_nominal_is_rejected_even_if_interval_contained(self):
        r = evaluated(offer_diameter="20.05", offer_lower_deviation="-0.05", offer_upper_deviation="0")
        self.assertEqual(r["status"], "REJECT")
        self.assertIn("DIAMETER_MISMATCH", r["reason_codes"])

    def test_missing_supplier_deviation_holds(self):
        r = evaluated(offer_upper_deviation="")
        self.assertEqual(r["status"], "HOLD")
        self.assertIn("OFFER_UPPER_DEVIATION_MISSING", r["reason_codes"])

    def test_missing_bom_deviation_holds(self):
        r = evaluated(bom_lower_deviation="")
        self.assertEqual(r["status"], "HOLD")
        self.assertIn("BOM_LOWER_DEVIATION_MISSING", r["reason_codes"])

    def test_multiple_missing_deviations_reported(self):
        r = evaluated(bom_lower_deviation="", offer_upper_deviation="")
        self.assertEqual(set(r["reason_codes"]), {"BOM_LOWER_DEVIATION_MISSING", "OFFER_UPPER_DEVIATION_MISSING"})

    def test_invalid_deviation_format_holds(self):
        for bad in ("NaN", "Infinity", "1e-2", "0,01", "±0.1", "−0.01", "0.01 mm", "-.01", "0" * 45, "9" * 5000):
            with self.subTest(value=bad[:25]):
                r = evaluated(offer_upper_deviation=bad)
                self.assertEqual(r["status"], "HOLD")
                self.assertIn("OFFER_UPPER_DEVIATION_INVALID", r["reason_codes"])

    def test_inverted_tolerance_limits_holds(self):
        r = evaluated(offer_lower_deviation="+0.02", offer_upper_deviation="-0.01")
        self.assertEqual(r["status"], "HOLD")
        self.assertIn("OFFER_TOLERANCE_INTERVAL_INVALID", r["reason_codes"])

    def test_non_positive_physical_lower_bound_holds(self):
        r = evaluated(offer_lower_deviation="-21", offer_upper_deviation="0")
        self.assertEqual(r["status"], "HOLD")
        self.assertIn("OFFER_TOLERANCE_INTERVAL_INVALID", r["reason_codes"])

    def test_fully_negative_bom_interval_holds(self):
        r = evaluated(bom_lower_deviation="-22", bom_upper_deviation="-21")
        self.assertEqual(r["status"], "HOLD")
        self.assertIn("BOM_TOLERANCE_INTERVAL_INVALID", r["reason_codes"])

    def test_missing_or_unsupported_diameter_units_hold(self):
        for unit in ("", "inch"):
            with self.subTest(unit=unit):
                self.assertEqual(evaluated(offer_diameter_unit=unit)["status"], "HOLD")

    def test_missing_nominal_holds(self):
        self.assertEqual(evaluated(offer_diameter="")["status"], "HOLD")

    def test_revision_and_order_unit_gates_remain(self):
        self.assertEqual(evaluated(offer_rev="A")["status"], "REJECT")
        self.assertEqual(evaluated(offer_unit="box")["status"], "REJECT")

    def test_part_code_mismatch_still_rejected(self):
        self.assertEqual(evaluated(offer_code="COUP-201")["status"], "REJECT")

    def test_missing_code_policy_still_configurable(self):
        pair = sample(offer_code="")
        self.assertEqual(decision(pair, diameter_policy="explicit-tolerance")["status"], "MATCH_CANDIDATE")
        strict = decision(pair, code_policy="require-both-codes", diameter_policy="explicit-tolerance")
        self.assertEqual(strict["status"], "REVIEW")
        self.assertIn("PART_CODE_MISSING", strict["reason_codes"])

    def test_tolerance_missing_precedes_other_mismatch(self):
        self.assertEqual(evaluated(offer_rev="A", offer_upper_deviation="")["status"], "HOLD")

    def test_missing_required_column_fails(self):
        row = sample()
        row.pop("bom_lower_deviation")
        with self.assertRaisesRegex(ValueError, "bom_lower_deviation"):
            decision(row, diameter_policy="explicit-tolerance")

    def test_default_and_explicit_length_need_no_tolerance_columns(self):
        row = sample()
        for col in ("bom_lower_deviation", "bom_upper_deviation", "offer_lower_deviation", "offer_upper_deviation"):
            row.pop(col)
        self.assertEqual(decision(row)["status"], "MATCH_CANDIDATE")
        self.assertEqual(decision(row, diameter_policy="explicit-length")["status"], "MATCH_CANDIDATE")

    def test_never_authorizes_procurement_or_leaks_measurements(self):
        r = evaluated(offer_diameter="0.020", offer_diameter_unit="m",
                      offer_lower_deviation="-0.00005", offer_upper_deviation="+0.00005")
        self.assertIs(r["human_approval_required"], True)
        encoded = json.dumps(r)
        self.assertNotIn("0.00005", encoded)
        self.assertNotIn("shaft coupling", encoded)


class ToleranceCsvTests(unittest.TestCase):
    def test_demo_has_expected_result_counts(self):
        report = inspect_csv(DEMO, diameter_policy="explicit-tolerance")
        self.assertEqual(report["pair_count"], 22)
        self.assertEqual(report["counts"], {"MATCH_CANDIDATE": 7, "REJECT": 9, "HOLD": 5, "REVIEW": 1})
        self.assertIs(report["purchase_authorized"], False)
        self.assertEqual(report["diameter_policy"], "explicit-tolerance")

    def test_demo_strict_code_policy_changes_only_code_missing(self):
        a = inspect_csv(DEMO, diameter_policy="explicit-tolerance")
        b = inspect_csv(DEMO, diameter_policy="explicit-tolerance", code_policy="require-both-codes")
        a_map = {r["id"]: r["status"] for r in a["results"]}
        b_map = {r["id"]: r["status"] for r in b["results"]}
        changed = [(k, a_map[k], b_map[k]) for k in a_map if a_map[k] != b_map[k]]
        self.assertEqual(changed, [("TOL-16", "MATCH_CANDIDATE", "REVIEW")])

    def test_csv_input_not_modified(self):
        before = hashlib.sha256(DEMO.read_bytes()).digest()
        inspect_csv(DEMO, diameter_policy="explicit-tolerance")
        self.assertEqual(before, hashlib.sha256(DEMO.read_bytes()).digest())

    def test_missing_deviation_column_fails(self):
        with tempfile.TemporaryDirectory() as path:
            row = sample()
            row.pop("offer_lower_deviation")
            file = Path(path) / "missing.csv"
            with file.open("w", encoding="utf-8", newline="") as h:
                writer = csv.DictWriter(h, fieldnames=row.keys())
                writer.writeheader()
                writer.writerow(row)
            with self.assertRaisesRegex(ValueError, "offer_lower_deviation"):
                inspect_csv(file, diameter_policy="explicit-tolerance")

    def test_cli_tolerance_mode(self):
        cp = subprocess.run([sys.executable, "-B", str(ROOT / "bom_revision_guard.py"),
                            "--input", str(DEMO), "--diameter-policy", "explicit-tolerance"],
                            cwd=ROOT, capture_output=True, text=True, timeout=15)
        self.assertEqual(cp.returncode, 0, cp.stderr)
        report = json.loads(cp.stdout)
        self.assertEqual(report["counts"], {"MATCH_CANDIDATE": 7, "REJECT": 9, "HOLD": 5, "REVIEW": 1})

    def test_original_demo_counts_unchanged(self):
        report = inspect_csv(ROOT / "examples" / "synthetic_pairs.csv")
        self.assertEqual(report["counts"], {"MATCH_CANDIDATE": 3, "REJECT": 3, "HOLD": 1, "REVIEW": 1})
        report2 = inspect_csv(ROOT / "examples" / "diameter_units_pairs.csv", diameter_policy="explicit-length")
        self.assertEqual(report2["counts"], {"MATCH_CANDIDATE": 5, "REJECT": 4, "HOLD": 3, "REVIEW": 1})

    def test_synthetic_no_private_identifiers(self):
        data = DEMO.read_text(encoding="utf-8")
        for token in ("@", "C:\\Users", "http", "musta", "mrkahraman"):
            self.assertNotIn(token, data)


if __name__ == "__main__":
    unittest.main()
