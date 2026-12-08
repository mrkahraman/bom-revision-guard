"""Offline, explainable BOM-to-offer pair checks. Never approves a purchase."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Mapping

REQUIRED_COLUMNS = (
    "id",
    "bom_name", "bom_code", "bom_rev", "bom_diameter", "bom_unit",
    "offer_name", "offer_code", "offer_rev", "offer_diameter", "offer_unit",
)


def normalized_description(value: str) -> str:
    """Use the simple, deliberately English-only R01 baseline normalization."""
    return " ".join(re.findall(r"[a-z0-9]+", value.lower()))


def decision(pair: Mapping[str, str]) -> dict[str, object]:
    """Classify one preselected BOM/offer pair, never a full catalog search."""
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in pair]
    if missing_columns:
        raise ValueError("Missing required column(s): " + ", ".join(missing_columns))

    missing_required = [
        field.upper() + "_MISSING"
        for field in ("rev", "diameter", "unit")
        if not str(pair["bom_" + field] or "").strip()
        or not str(pair["offer_" + field] or "").strip()
    ]
    if missing_required:
        return _result(pair, "HOLD", missing_required)

    mismatches = [
        field.upper() + "_MISMATCH"
        for field in ("rev", "diameter", "unit")
        if str(pair["bom_" + field]).strip() != str(pair["offer_" + field]).strip()
    ]
    if mismatches:
        return _result(pair, "REJECT", mismatches)

    bom_code = str(pair["bom_code"] or "").strip()
    offer_code = str(pair["offer_code"] or "").strip()
    if bom_code and offer_code:
        if bom_code != offer_code:
            return _result(pair, "REJECT", ["CODE_CONFLICT"])
        # Added public-demo safeguard: never recommend with missing descriptions.
        bom_name = normalized_description(str(pair["bom_name"] or ""))
        offer_name = normalized_description(str(pair["offer_name"] or ""))
        if not bom_name or not offer_name:
            return _result(pair, "HOLD", ["DESCRIPTION_MISSING_OR_UNSUPPORTED"])
        if bom_name != offer_name:
            return _result(pair, "REVIEW", ["CODE_MATCH_DESCRIPTION_CONFLICT"])
        return _result(pair, "MATCH_CANDIDATE", ["CODE_AND_DESCRIPTION_MATCH"])

    bom_name = normalized_description(str(pair["bom_name"] or ""))
    offer_name = normalized_description(str(pair["offer_name"] or ""))
    if not bom_name or not offer_name:
        return _result(pair, "HOLD", ["DESCRIPTION_MISSING_OR_UNSUPPORTED"])
    if bom_name == offer_name:
        return _result(pair, "MATCH_CANDIDATE", ["NORMALIZED_DESCRIPTION_MATCH"])
    return _result(pair, "REVIEW", ["DESCRIPTION_NOT_EXACT"])


def _result(pair: Mapping[str, str], status: str, reasons: list[str]) -> dict[str, object]:
    """Exclude raw descriptions, prices, and local paths from output."""
    return {"id": str(pair["id"]), "status": status, "reason_codes": reasons,
            "human_approval_required": True}


def inspect_csv(path: Path) -> dict[str, object]:
    """Read an input CSV and return a JSON-serializable inspection report."""
    decisions = []
    seen_ids: set[str] = set()
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError("Input CSV headers are empty or duplicated")
        missing = [key for key in REQUIRED_COLUMNS if key not in reader.fieldnames]
        if missing:
            raise ValueError("Missing required column(s): " + ", ".join(missing))
        for row_number, row in enumerate(reader, start=2):
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f"Malformed CSV row at line {row_number}")
            identifier = row["id"].strip()
            if not identifier:
                raise ValueError(f"Missing row ID at line {row_number}")
            if identifier in seen_ids:
                raise ValueError(f"Duplicate row ID at line {row_number}")
            seen_ids.add(identifier)
            decisions.append(decision(row))
    if not decisions:
        raise ValueError("Input CSV contains no comparison pairs")
    counts = Counter(item["status"] for item in decisions)
    return {"tool": "bom-revision-guard", "mode": "read-only-offline", "pair_count": len(decisions),
            "counts": {key: counts.get(key, 0) for key in ("MATCH_CANDIDATE", "REJECT", "HOLD", "REVIEW")},
            "purchase_authorized": False, "results": decisions}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inspect BOM/offer pairs without making purchasing decisions")
    parser.add_argument("--input", type=Path, required=True, help="CSV containing preselected synthetic or permitted pairs")
    args = parser.parse_args(argv)
    try:
        result = inspect_csv(args.input)
    except (OSError, UnicodeError, csv.Error, ValueError) as exc:
        message = str(exc) if isinstance(exc, ValueError) else "Input could not be read or parsed"
        print("INPUT_REJECTED: " + message, file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
