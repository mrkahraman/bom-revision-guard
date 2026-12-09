"""BOM-02: explicit physical length vs order-quantity units.

These are synthetic checks only; exact nominal length equality is not tolerance approval.
"""

from __future__ import annotations

import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from bom_revision_guard import decision, inspect_csv

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "diameter_units_pairs.csv"


def sample(**changes: str) -> dict[str, str]:
    row = {
        "id": "DIM-CASE", "bom_name": "shaft coupling steel", "bom_code": "COUP-200",
        "bom_rev": "B", "bom_diameter": "20", "bom_unit": "ea",
        "offer_name": "shaft coupling steel", "offer_code": "COUP-200",
        "offer_rev": "B", "offer_diameter": "20", "offer_unit": "ea",
        "bom_diameter_unit": "mm", "offer_diameter_unit": "mm",
    }
    row.update(changes)
    return row


def measured(**changes: str) -> dict[str, object]:
    return decision(sample(**changes), diameter_policy="explicit-length")


class LengthPolicyTests(unittest.TestCase):
    def test_numeric_format_equality(self):
        self.assertEqual(measured(offer_diameter="20.0")["status"], "MATCH_CANDIDATE")

    def test_millimetres_to_metres(self):
        self.assertEqual(measured(offer_diameter="0.020", offer_diameter_unit="m")["status"], "MATCH_CANDIDATE")

    def test_centimetres_to_millimetres(self):
        self.assertEqual(measured(offer_diameter="2", offer_diameter_unit="cm")["status"], "MATCH_CANDIDATE")

    def test_metres_to_millimetres(self):
        self.assertEqual(measured(bom_diameter="0.020", bom_diameter_unit="m")["status"], "MATCH_CANDIDATE")

    def test_different_nominal_lengths_reject(self):
        r = measured(offer_diameter="0.022", offer_diameter_unit="m")
        self.assertEqual(r["status"], "REJECT")
        self.assertEqual(r["reason_codes"], ["DIAMETER_MISMATCH"])

    def test_same_numeral_different_units_mismatch(self):
        self.assertEqual(measured(offer_diameter="20", offer_diameter_unit="cm")["status"], "REJECT")

    def test_exact_nominal_no_tolerance_invented(self):
        self.assertEqual(measured(offer_diameter="20.0001")["status"], "REJECT")

    def test_order_unit_still_separate(self):
        r = measured(offer_diameter="0.020", offer_diameter_unit="m", offer_unit="box")
        self.assertEqual(r["status"], "REJECT")
        self.assertEqual(r["reason_codes"], ["UNIT_MISMATCH"])

    def test_missing_diameter_unit_holds(self):
        r = measured(offer_diameter_unit="")
        self.assertEqual(r["status"], "HOLD")
        self.assertIn("OFFER_DIAMETER_UNIT_MISSING", r["reason_codes"])

    def test_unsupported_unit_holds_without_guessing(self):
        r = measured(offer_diameter_unit="inch")
        self.assertEqual(r["status"], "HOLD")
        self.assertIn("OFFER_DIAMETER_UNIT_UNSUPPORTED", r["reason_codes"])

    def test_inline_unit_not_automatically_parsed(self):
        r = measured(offer_diameter="20 mm")
        self.assertEqual(r["status"], "HOLD")
        self.assertIn("OFFER_DIAMETER_INVALID", r["reason_codes"])

    def test_invalid_nonfinite_number_holds(self):
        for value in ("NaN", "Infinity", "1e3", "20,0", "-20", "0", "0.00", "+20"):
            with self.subTest(value=value):
                r = measured(offer_diameter=value)
                self.assertEqual(r["status"], "HOLD")
                self.assertIn("OFFER_DIAMETER_INVALID", r["reason_codes"])

    def test_long_number_holds_without_expensive_processing(self):
        self.assertEqual(measured(offer_diameter="1" * 4000)["status"], "HOLD")

    def test_missing_diameter_value_is_hold(self):
        self.assertEqual(measured(offer_diameter="")["reason_codes"], ["DIAMETER_MISSING"])

    def test_revision_mismatch_still_rejects(self):
        self.assertEqual(measured(offer_rev="A")["status"], "REJECT")

    def test_code_policies_still_compose(self):
        row = sample(offer_code="", offer_diameter="0.020", offer_diameter_unit="m")
        self.assertEqual(decision(row, diameter_policy="explicit-length")["status"], "MATCH_CANDIDATE")
        strict = decision(row, code_policy="require-both-codes", diameter_policy="explicit-length")
        self.assertEqual(strict["status"], "REVIEW")
        self.assertIn("PART_CODE_MISSING", strict["reason_codes"])

    def test_missing_required_column_rejected(self):
        row = sample()
        row.pop("offer_diameter_unit")
        with self.assertRaisesRegex(ValueError, "offer_diameter_unit"):
            decision(row, diameter_policy="explicit-length")

    def test_unsupported_policy_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unsupported diameter policy"):
            decision(sample(), diameter_policy="guess-units")

    def test_old_default_is_text_comparison(self):
        old = sample(offer_diameter="20.0")
        self.assertEqual(decision(old)["status"], "REJECT")
        self.assertEqual(decision(old, code_policy="require-both-codes")["status"], "REJECT")

    def test_legacy_requires_no_extra_columns(self):
        row = sample()
        row.pop("bom_diameter_unit")
        row.pop("offer_diameter_unit")
        self.assertEqual(decision(row)["status"], "MATCH_CANDIDATE")

    def test_no_purchase_approval(self):
        r = measured(offer_diameter="0.020", offer_diameter_unit="m")
        self.assertTrue(r["human_approval_required"])
        self.assertNotIn("purchase_authorized", r)


class LengthCsvTests(unittest.TestCase):
    def test_explicit_demo_expected_counts(self):
        report = inspect_csv(DEMO, diameter_policy="explicit-length")
        self.assertEqual(report["pair_count"], 13)
        self.assertEqual(report["counts"], {"MATCH_CANDIDATE": 5, "REJECT": 4, "HOLD": 3, "REVIEW": 1})
        self.assertEqual(report["diameter_policy"], "explicit-length")
        self.assertFalse(report["purchase_authorized"])

    def test_explicit_demo_strict_code_counts(self):
        report = inspect_csv(DEMO, diameter_policy="explicit-length", code_policy="require-both-codes")
        self.assertEqual(report["counts"], {"MATCH_CANDIDATE": 4, "REJECT": 4, "HOLD": 3, "REVIEW": 2})

    def test_missing_columns_in_csv_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "short.csv"
            source = sample()
            source.pop("offer_diameter_unit")
            with path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=source.keys())
                writer.writeheader()
                writer.writerow(source)
            with self.assertRaisesRegex(ValueError, "offer_diameter_unit"):
                inspect_csv(path, diameter_policy="explicit-length")

    def test_cli_select_explicit_length(self):
        cp = subprocess.run(
            [sys.executable, "-B", str(ROOT / "bom_revision_guard.py"),
             "--input", str(DEMO), "--diameter-policy", "explicit-length"],
            cwd=ROOT, capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(cp.returncode, 0, cp.stderr)
        self.assertEqual(json.loads(cp.stdout)["counts"]["MATCH_CANDIDATE"], 5)

    def test_legacy_default_demo_unchanged(self):
        report = inspect_csv(ROOT / "examples" / "synthetic_pairs.csv")
        self.assertEqual(report["counts"], {"MATCH_CANDIDATE": 3, "REJECT": 3, "HOLD": 1, "REVIEW": 1})
        self.assertEqual(report["diameter_policy"], "legacy-text")

    def test_new_demo_contains_no_private_values(self):
        data = DEMO.read_text(encoding="utf-8")
        for token in ("@", "C:\\Users", "http", "musta", "mrkahraman"):
            self.assertNotIn(token, data)


if __name__ == "__main__":
    unittest.main()
