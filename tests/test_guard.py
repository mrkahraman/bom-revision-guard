"""Independent safety and behavior checks for BOM Revision Guard."""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from bom_revision_guard import REQUIRED_COLUMNS, decision, inspect_csv, normalized_description

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "synthetic_pairs.csv"


def row(**changes: str) -> dict[str, str]:
    base = dict(id="T-001", bom_name="roller bearing series 100 steel", bom_code="BRG-100",
                bom_rev="B", bom_diameter="20", bom_unit="ea",
                offer_name="roller bearing series 100 steel", offer_code="BRG-100",
                offer_rev="B", offer_diameter="20", offer_unit="ea")
    base.update(changes)
    return base


class DecisionTests(unittest.TestCase):
    def test_exact_code_match_candidate(self):
        self.assertEqual(decision(row())["status"], "MATCH_CANDIDATE")

    def test_equal_code_with_different_description_requires_review(self):
        answer = decision(row(offer_name="roller bearing ser. 100"))
        self.assertEqual(answer["status"], "REVIEW")
        self.assertEqual(answer["reason_codes"], ["CODE_MATCH_DESCRIPTION_CONFLICT"])

    def test_normalized_name_match_when_code_missing(self):
        answer = decision(row(offer_code="", offer_name="ROLLER BEARING SERIES 100 STEEL"))
        self.assertEqual(answer["status"], "MATCH_CANDIDATE")
        self.assertEqual(answer["reason_codes"], ["NORMALIZED_DESCRIPTION_MATCH"])

    def test_revision_mismatch_rejected(self):
        answer = decision(row(offer_rev="A"))
        self.assertEqual(answer["status"], "REJECT")
        self.assertIn("REV_MISMATCH", answer["reason_codes"])

    def test_diameter_mismatch_rejected(self):
        self.assertEqual(decision(row(offer_diameter="22"))["status"], "REJECT")

    def test_unit_mismatch_rejected(self):
        self.assertEqual(decision(row(offer_unit="box"))["status"], "REJECT")

    def test_multiple_mismatches_all_reported(self):
        answer = decision(row(offer_rev="A", offer_diameter="22"))
        self.assertEqual(set(answer["reason_codes"]), {"REV_MISMATCH", "DIAMETER_MISMATCH"})

    def test_conflicting_codes_rejected_even_when_name_equal(self):
        self.assertEqual(decision(row(offer_code="BRG-101"))["reason_codes"], ["CODE_CONFLICT"])

    def test_missing_revision_is_hold(self):
        self.assertEqual(decision(row(offer_rev=""))["status"], "HOLD")

    def test_missing_diameter_is_hold(self):
        self.assertEqual(decision(row(bom_diameter=""))["status"], "HOLD")

    def test_missing_unit_is_hold(self):
        self.assertEqual(decision(row(offer_unit=""))["status"], "HOLD")

    def test_missing_technical_field_takes_precedence(self):
        self.assertEqual(decision(row(offer_rev="", offer_code="BRG-101"))["status"], "HOLD")

    def test_ambiguous_description_requires_review(self):
        self.assertEqual(decision(row(offer_code="", offer_name="different part"))["status"], "REVIEW")

    def test_missing_description_is_hold_even_with_equal_code(self):
        self.assertEqual(decision(row(offer_name=""))["status"], "HOLD")

    def test_only_unsupported_characters_are_not_considered_equal(self):
        self.assertEqual(decision(row(bom_name="Ø", offer_name="Ø", bom_code="", offer_code=""))["status"], "HOLD")

    def test_missing_column_fails(self):
        with self.assertRaisesRegex(ValueError, "offer_unit"):
            pair = row()
            pair.pop("offer_unit")
            decision(pair)

    def test_human_approval_always_required(self):
        for kwargs in ({}, {"offer_rev": "A"}, {"offer_unit": ""}, {"offer_code": "", "offer_name": "other"}):
            self.assertIs(decision(row(**kwargs))["human_approval_required"], True)

    def test_no_raw_description_in_output(self):
        self.assertNotIn("roller bearing", json.dumps(decision(row())))

    def test_ascii_normalization_reproduces_r01(self):
        self.assertEqual(normalized_description("Steel  Roller-Bearing 20"), "steel roller bearing 20")


class CsvTests(unittest.TestCase):
    def test_example_pairs_expected(self):
        report = inspect_csv(DEMO)
        self.assertEqual(report["pair_count"], 8)
        self.assertEqual(report["counts"], {"MATCH_CANDIDATE": 3, "REJECT": 3, "HOLD": 1, "REVIEW": 1})
        self.assertIs(report["purchase_authorized"], False)

    def test_example_input_unchanged(self):
        before = hashlib.sha256(DEMO.read_bytes()).digest()
        inspect_csv(DEMO)
        self.assertEqual(before, hashlib.sha256(DEMO.read_bytes()).digest())

    def test_cli_writes_json_only_to_stdout(self):
        result = subprocess.run([sys.executable, "-B", str(ROOT / "bom_revision_guard.py"), "--input", str(DEMO)],
                                cwd=ROOT, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["pair_count"], 8)

    def test_duplicate_ids_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dupes.csv"
            with path.open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=REQUIRED_COLUMNS)
                writer.writeheader()
                writer.writerow(row())
                writer.writerow(row())
            with self.assertRaisesRegex(ValueError, "Duplicate row ID"):
                inspect_csv(path)

    def test_missing_header_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "invalid.csv"
            path.write_text("id,bom_name\nA,B\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Missing required column"):
                inspect_csv(path)

    def test_empty_csv_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "empty.csv"
            path.write_text(",".join(REQUIRED_COLUMNS) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "no comparison pairs"):
                inspect_csv(path)

    def test_malformed_csv_row_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.csv"
            path.write_text(",".join(REQUIRED_COLUMNS) + "\nx\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Malformed CSV row"):
                inspect_csv(path)

    def test_demo_file_contains_no_customer_identifiers(self):
        content = DEMO.read_text(encoding="utf-8")
        for token in ("@", "C:\\Users", "http", "musta", "mrkahraman"):
            self.assertNotIn(token, content)


if __name__ == "__main__":
    unittest.main()
