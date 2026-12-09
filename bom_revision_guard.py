"""Offline, explainable BOM-to-offer pair checks. Never approves a purchase."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from decimal import Decimal, localcontext
from collections import Counter
from pathlib import Path
from typing import Mapping

REQUIRED_COLUMNS = (
    "id",
    "bom_name", "bom_code", "bom_rev", "bom_diameter", "bom_unit",
    "offer_name", "offer_code", "offer_rev", "offer_diameter", "offer_unit",
)

CODE_POLICIES = ("description-fallback", "require-both-codes")
DIAMETER_POLICIES = ("legacy-text", "explicit-length", "explicit-tolerance")
DIMENSION_COLUMNS = ("bom_diameter_unit", "offer_diameter_unit")
TOLERANCE_COLUMNS = (
    "bom_lower_deviation", "bom_upper_deviation",
    "offer_lower_deviation", "offer_upper_deviation",
)
# Deliberately only unambiguous length units; these scale exactly into millimetres.
LENGTH_TO_MM = {"mm": Decimal("1"), "cm": Decimal("10"), "m": Decimal("1000")}
# Bound input length and numerical precision; never infer or round an invalid value.
DECIMAL_TEXT = re.compile(r"[0-9]+(?:\.[0-9]+)?\Z")
SIGNED_DECIMAL_TEXT = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?\Z")


def positive_length_mm(number: str, unit: str) -> Decimal | None:
    """Normalize a positive decimal length to millimetres, exactly, or reject it."""
    number = number.strip()
    if len(number) > 40 or not DECIMAL_TEXT.fullmatch(number):
        return None
    if unit not in LENGTH_TO_MM:
        return None
    # 40 digits + up to 3 decimal shifts; 80 digits leaves no rounding.
    with localcontext() as ctx:
        ctx.prec = 80
        value = Decimal(number)
        if value <= 0:
            return None
        return value * LENGTH_TO_MM[unit]



def signed_deviation_mm(number: str, unit: str) -> Decimal | None:
    """Normalize a signed deviation into mm; no rounding or unit guessing."""
    number = number.strip()
    if len(number) > 40 or not SIGNED_DECIMAL_TEXT.fullmatch(number):
        return None
    if unit not in LENGTH_TO_MM:
        return None
    with localcontext() as ctx:
        ctx.prec = 80
        return Decimal(number) * LENGTH_TO_MM[unit]


def normalized_description(value: str) -> str:
    """Use the simple, deliberately English-only R01 baseline normalization."""
    return " ".join(re.findall(r"[a-z0-9]+", value.lower()))


def decision(pair: Mapping[str, str], *, code_policy: str = "description-fallback",
             diameter_policy: str = "legacy-text") -> dict[str, object]:
    """Classify a preselected BOM/offer pair, never authorize procurement."""
    if code_policy not in CODE_POLICIES:
        raise ValueError("Unsupported code policy")
    if diameter_policy not in DIAMETER_POLICIES:
        raise ValueError("Unsupported diameter policy")
    required = REQUIRED_COLUMNS
    if diameter_policy in ("explicit-length", "explicit-tolerance"):
        required += DIMENSION_COLUMNS
    if diameter_policy == "explicit-tolerance":
        required += TOLERANCE_COLUMNS
    missing_columns = [column for column in required if column not in pair]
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

    # Missing/unsupported physical dimensions are insufficient information,
    # not proof that two engineering parts are different. As with missing rev,
    # a HOLD precedes mismatch decisions.
    lengths_mm: dict[str, Decimal] = {}
    if diameter_policy in ("explicit-length", "explicit-tolerance"):
        cannot_check: list[str] = []
        for side in ("bom", "offer"):
            unit = str(pair[f"{side}_diameter_unit"] or "").strip()
            unit_name = side.upper() + "_DIAMETER_UNIT_"
            if not unit:
                cannot_check.append(unit_name + "MISSING")
            elif unit not in LENGTH_TO_MM:
                cannot_check.append(unit_name + "UNSUPPORTED")
            # Detect malformed/zero length independently of unit validity.
            number = str(pair[f"{side}_diameter"] or "").strip()
            value = positive_length_mm(number, "mm")
            if value is None:
                cannot_check.append(side.upper() + "_DIAMETER_INVALID")
            if unit in LENGTH_TO_MM and value is not None:
                lengths_mm[side] = positive_length_mm(number, unit)
        if cannot_check:
            return _result(pair, "HOLD", cannot_check)

    # Validate explicit deviation intervals before comparing specifications.
    # Malformed inputs are incomplete evidence (HOLD), never tolerance failures.
    tolerance_intervals_mm: dict[str, tuple[Decimal, Decimal]] = {}
    if diameter_policy == "explicit-tolerance":
        cannot_check = []
        for side in ("bom", "offer"):
            deviations_mm: dict[str, Decimal] = {}
            for limit in ("lower", "upper"):
                text = str(pair[f"{side}_{limit}_deviation"] or "").strip()
                reason_prefix = f"{side.upper()}_{limit.upper()}_DEVIATION_"
                if not text:
                    cannot_check.append(reason_prefix + "MISSING")
                    continue
                value_mm = signed_deviation_mm(text, str(pair[f"{side}_diameter_unit"]).strip())
                if value_mm is None:
                    cannot_check.append(reason_prefix + "INVALID")
                    continue
                deviations_mm[limit] = value_mm
            if len(deviations_mm) == 2:
                with localcontext() as ctx:
                    ctx.prec = 80
                    low = lengths_mm[side] + deviations_mm["lower"]
                    high = lengths_mm[side] + deviations_mm["upper"]
                if low <= 0 or low > high:
                    cannot_check.append(f"{side.upper()}_TOLERANCE_INTERVAL_INVALID")
                else:
                    tolerance_intervals_mm[side] = (low, high)
        if cannot_check:
            return _result(pair, "HOLD", cannot_check)

    mismatches = []
    if str(pair["bom_rev"]).strip() != str(pair["offer_rev"]).strip():
        mismatches.append("REV_MISMATCH")
    if diameter_policy in ("explicit-length", "explicit-tolerance"):
        if lengths_mm["bom"] != lengths_mm["offer"]:
            mismatches.append("DIAMETER_MISMATCH")
    elif str(pair["bom_diameter"]).strip() != str(pair["offer_diameter"]).strip():
        mismatches.append("DIAMETER_MISMATCH")
    # 'ea', 'box' etc. denote order quantity, NOT the physical length unit.
    if str(pair["bom_unit"]).strip() != str(pair["offer_unit"]).strip():
        mismatches.append("UNIT_MISMATCH")
    if diameter_policy == "explicit-tolerance":
        required_lower, required_upper = tolerance_intervals_mm["bom"]
        offered_lower, offered_upper = tolerance_intervals_mm["offer"]
        # Supplier's entire stated range must be a subset of requested limits.
        if offered_lower < required_lower:
            mismatches.append("TOLERANCE_LOWER_LIMIT_OUTSIDE")
        if offered_upper > required_upper:
            mismatches.append("TOLERANCE_UPPER_LIMIT_OUTSIDE")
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
    if code_policy == "require-both-codes":
        reasons = ["PART_CODE_MISSING"]
        if bom_name != offer_name:
            reasons.append("DESCRIPTION_NOT_EXACT")
        return _result(pair, "REVIEW", reasons)
    if bom_name == offer_name:
        return _result(pair, "MATCH_CANDIDATE", ["NORMALIZED_DESCRIPTION_MATCH"])
    return _result(pair, "REVIEW", ["DESCRIPTION_NOT_EXACT"])


def _result(pair: Mapping[str, str], status: str, reasons: list[str]) -> dict[str, object]:
    """Exclude raw descriptions, prices, and local paths from output."""
    return {"id": str(pair["id"]), "status": status, "reason_codes": reasons,
            "human_approval_required": True}


def inspect_csv(path: Path, *, code_policy: str = "description-fallback",
                diameter_policy: str = "legacy-text") -> dict[str, object]:
    """Read input pairs and return an explainable JSON inspection report."""
    if code_policy not in CODE_POLICIES:
        raise ValueError("Unsupported code policy")
    if diameter_policy not in DIAMETER_POLICIES:
        raise ValueError("Unsupported diameter policy")
    decisions = []
    seen_ids: set[str] = set()
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError("Input CSV headers are empty or duplicated")
        required = REQUIRED_COLUMNS
        if diameter_policy in ("explicit-length", "explicit-tolerance"):
            required += DIMENSION_COLUMNS
        if diameter_policy == "explicit-tolerance":
            required += TOLERANCE_COLUMNS
        missing = [key for key in required if key not in reader.fieldnames]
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
            decisions.append(decision(row, code_policy=code_policy, diameter_policy=diameter_policy))
    if not decisions:
        raise ValueError("Input CSV contains no comparison pairs")
    counts = Counter(item["status"] for item in decisions)
    return {"tool": "bom-revision-guard", "mode": "read-only-offline",
            "code_policy": code_policy, "diameter_policy": diameter_policy,
            "pair_count": len(decisions),
            "counts": {key: counts.get(key, 0) for key in ("MATCH_CANDIDATE", "REJECT", "HOLD", "REVIEW")},
            "purchase_authorized": False, "results": decisions}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inspect BOM/offer pairs without making purchasing decisions")
    parser.add_argument("--input", type=Path, required=True, help="CSV containing preselected synthetic or permitted pairs")
    parser.add_argument("--code-policy", choices=CODE_POLICIES, default="description-fallback",
                        help="Comparison policy; default preserves the v0.1 baseline")
    parser.add_argument("--diameter-policy", choices=DIAMETER_POLICIES, default="legacy-text",
                        help="Opt-in explicit physical length or tolerance intervals; default preserves old text comparison")
    args = parser.parse_args(argv)
    try:
        result = inspect_csv(args.input, code_policy=args.code_policy,
                             diameter_policy=args.diameter_policy)
    except (OSError, UnicodeError, csv.Error, ValueError) as exc:
        message = str(exc) if isinstance(exc, ValueError) else "Input could not be read or parsed"
        print("INPUT_REJECTED: " + message, file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
