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




class CodePolicyTests(unittest.TestCase):
    def test_existing_default_remains_description_fallback(self):
        r = decision(row(offer_code=""))
        self.assertEqual(r["status"], "MATCH_CANDIDATE")
        self.assertEqual(r["reason_codes"], ["NORMALIZED_DESCRIPTION_MATCH"])

    def test_strict_missing_offer_code_goes_to_review(self):
        r = decision(row(offer_code=""), code_policy="require-both-codes")
        self.assertEqual(r["status"], "REVIEW")
        self.assertEqual(r["reason_codes"], ["PART_CODE_MISSING"])
        self.assertTrue(r["human_approval_required"])

    def test_strict_missing_bom_code_goes_to_review(self):
        r = decision(row(bom_code=""), code_policy="require-both-codes")
        self.assertEqual(r["status"], "REVIEW")
        self.assertIn("PART_CODE_MISSING", r["reason_codes"])

    def test_strict_both_codes_missing_goes_to_review(self):
        r = decision(row(bom_code="", offer_code=""), code_policy="require-both-codes")
        self.assertEqual(r["status"], "REVIEW")

    def test_strict_missing_code_and_conflicting_description_reports_both(self):
        r = decision(row(offer_code="", offer_name="a different part"),
                     code_policy="require-both-codes")
        self.assertEqual(r["status"], "REVIEW")
        self.assertEqual(r["reason_codes"], ["PART_CODE_MISSING", "DESCRIPTION_NOT_EXACT"])

    def test_strict_missing_description_still_holds(self):
        r = decision(row(offer_code="", offer_name=""), code_policy="require-both-codes")
        self.assertEqual(r["status"], "HOLD")
        self.assertEqual(r["reason_codes"], ["DESCRIPTION_MISSING_OR_UNSUPPORTED"])

    def test_strict_missing_revision_takes_precedence(self):
        r = decision(row(offer_code="", offer_rev=""), code_policy="require-both-codes")
        self.assertEqual(r["status"], "HOLD")
        self.assertEqual(r["reason_codes"], ["REV_MISSING"])

    def test_strict_dimension_mismatch_takes_precedence(self):
        r = decision(row(offer_code="", offer_diameter="22"), code_policy="require-both-codes")
        self.assertEqual(r["status"], "REJECT")
        self.assertEqual(r["reason_codes"], ["DIAMETER_MISMATCH"])

    def test_strict_complete_code_match_is_candidate(self):
        r = decision(row(), code_policy="require-both-codes")
        self.assertEqual(r["status"], "MATCH_CANDIDATE")

    def test_strict_code_conflict_still_rejects(self):
        r = decision(row(offer_code="BRG-101"), code_policy="require-both-codes")
        self.assertEqual(r["status"], "REJECT")

    def test_strict_demo_counts(self):
        report = inspect_csv(DEMO, code_policy="require-both-codes")
        self.assertEqual(report["code_policy"], "require-both-codes")
        self.assertEqual(report["counts"], {"MATCH_CANDIDATE": 1, "REJECT": 3, "HOLD": 1, "REVIEW": 3})
        self.assertFalse(report["purchase_authorized"])
        self.assertTrue(all(x["human_approval_required"] for x in report["results"]))

    def test_default_report_declares_policy(self):
        report = inspect_csv(DEMO)
        self.assertEqual(report["code_policy"], "description-fallback")
        self.assertEqual(report["counts"]["MATCH_CANDIDATE"], 3)

    def test_invalid_policy_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unsupported code policy"):
            decision(row(), code_policy="allow-all")
        with self.assertRaisesRegex(ValueError, "Unsupported code policy"):
            inspect_csv(DEMO, code_policy="allow-all")

    def test_cli_policy_argument(self):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "bom_revision_guard.py"),
             "--input", str(DEMO), "--code-policy", "require-both-codes"],
            cwd=ROOT, capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["counts"]["MATCH_CANDIDATE"], 1)
        self.assertEqual(report["code_policy"], "require-both-codes")

    def test_strict_output_contains_no_raw_descriptions(self):
        report = inspect_csv(DEMO, code_policy="require-both-codes")
        self.assertNotIn("shaft coupling", json.dumps(report))
        self.assertFalse(report["purchase_authorized"])

if __name__ == "__main__":
    unittest.main()
