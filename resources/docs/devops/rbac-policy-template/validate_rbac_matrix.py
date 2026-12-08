#!/usr/bin/env python3
"""Validate an RBAC role matrix and compare it with an actual-access export."""

from __future__ import annotations

import argparse
import csv
import re
import sys
from datetime import date
from pathlib import Path

REQUIRED_COLUMNS = [
    "role_id",
    "role_name",
    "subject_type",
    "owner",
    "system",
    "environment",
    "access_level",
    "default_for_role",
    "approval_required",
    "approver",
    "mfa_required",
    "data_classification",
    "provisioning_method",
    "review_cadence_days",
    "business_justification",
    "expiry_or_exception",
    "notes",
]

VALID_ACCESS_LEVELS = {"read", "write", "approve", "manage", "admin"}
ADMIN_SHARE_THRESHOLD = 10.0
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path, help="Desired RBAC matrix CSV")
    parser.add_argument("--actual", type=Path, help="Actual access export CSV")
    parser.add_argument(
        "--sod",
        type=Path,
        help="Separation-of-duties conflicts CSV (default: sod-conflicts.csv next to the matrix)",
    )
    parser.add_argument("--today", type=date.fromisoformat, default=date.today())
    return parser.parse_args()


def load_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        rows = [{key: (value or "").strip() for key, value in row.items()} for row in reader]
        return list(reader.fieldnames or []), rows


def yes_no(value: str) -> bool:
    return value.lower() in {"yes", "true", "1"}


def embedded_date(value: str) -> date | None:
    match = DATE_RE.search(value)
    if not match:
        return None
    return date.fromisoformat(match.group(0))


def matrix_key(row: dict[str, str]) -> tuple[str, str, str, str]:
    return (
        row["role_name"],
        row["system"],
        row["environment"],
        row["access_level"],
    )


def validate_matrix(rows: list[dict[str, str]], today: date) -> tuple[list[str], dict[str, float | int]]:
    errors: list[str] = []

    for line, row in enumerate(rows, start=2):
        label = row.get("role_id") or f"row {line}"

        if row.get("access_level") not in VALID_ACCESS_LEVELS:
            errors.append(f"{label}: access_level must be one of {sorted(VALID_ACCESS_LEVELS)}")

        if not row.get("owner"):
            errors.append(f"{label}: owner is blank")

        if not row.get("business_justification"):
            errors.append(f"{label}: business_justification is blank")

        if yes_no(row.get("approval_required", "")) and not row.get("approver"):
            errors.append(f"{label}: approval is required but approver is blank")

        if row.get("role_name") == "contractor" and not embedded_date(row.get("expiry_or_exception", "")):
            errors.append(f"{label}: contractor row has no expiry date")

        expiry = embedded_date(row.get("expiry_or_exception", ""))
        if expiry and expiry < today:
            errors.append(f"{label}: exception expired on {expiry.isoformat()}")

        try:
            cadence = int(row.get("review_cadence_days", ""))
            if cadence < 1 or cadence > 365:
                errors.append(f"{label}: review_cadence_days must be between 1 and 365")
        except ValueError:
            errors.append(f"{label}: review_cadence_days is not a number")

    admin_rows = sum(1 for row in rows if row.get("access_level") == "admin")
    admin_share = (admin_rows / len(rows) * 100) if rows else 0.0
    if admin_share > ADMIN_SHARE_THRESHOLD:
        errors.append(
            f"admin concentration is {admin_share:.1f}% of matrix rows "
            f"(threshold {ADMIN_SHARE_THRESHOLD:.0f}%)"
        )

    metrics = {
        "rows": len(rows),
        "admin_rows": admin_rows,
        "admin_share": admin_share,
    }
    return errors, metrics


def load_conflicts(path: Path) -> list[tuple[str, str, str]]:
    _, rows = load_csv(path)
    return [(row["role_a"], row["role_b"], row["conflict"]) for row in rows]


def roles_conflict(role_a: str, role_b: str, conflicts: list[tuple[str, str, str]]) -> str | None:
    pair = {role_a, role_b}
    for conflict_a, conflict_b, reason in conflicts:
        if conflict_b == "any" and conflict_a in pair and len(pair) > 1:
            return reason
        if {conflict_a, conflict_b} == pair:
            return reason
    return None


def validate_drift(
    matrix_rows: list[dict[str, str]],
    actual_rows: list[dict[str, str]],
    conflicts: list[tuple[str, str, str]],
    today: date,
) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    expected = {matrix_key(row) for row in matrix_rows}

    for row in actual_rows:
        key = matrix_key(row)
        user = row.get("user", "unknown")
        system_path = f"{row['role_name']}/{row['system']}/{row['environment']}/{row['access_level']}"

        if key not in expected:
            errors.append(f"unexpected-grant: {user} has {system_path}, which is not in the matrix")

        try:
            idle_days = int(row.get("last_used_days", "0") or "0")
        except ValueError:
            idle_days = 0
        if idle_days > 90:
            warnings.append(f"unused-assignment: {user} has not used {system_path} in {idle_days} days")

        if row.get("role_name") == "contractor" and not row.get("expires_at"):
            errors.append(f"contractor-expiry: {user} has contractor access with no expires_at")

        if row.get("expires_at"):
            expires = date.fromisoformat(row["expires_at"])
            if expires < today:
                errors.append(f"expired-grant: {user} access expired on {expires.isoformat()}")

    roles_by_user: dict[str, set[str]] = {}
    for row in actual_rows:
        roles_by_user.setdefault(row.get("user", "unknown"), set()).add(row["role_name"])

    for user, roles in sorted(roles_by_user.items()):
        role_list = sorted(roles)
        for index, role_a in enumerate(role_list):
            for role_b in role_list[index + 1 :]:
                reason = roles_conflict(role_a, role_b, conflicts)
                if reason:
                    errors.append(f"sod-conflict: {user} holds {role_a} + {role_b} ({reason})")

    return errors, warnings


def print_matrix_section(matrix_errors: list[str], metrics: dict[str, float | int]) -> None:
    if matrix_errors:
        for error in matrix_errors:
            print(f"FAIL {error}")
    else:
        print("PASS matrix rows: required fields, owners, approvers, expiries and cadences are valid")
        print(
            f"PASS admin concentration: {metrics['admin_share']:.1f}% of matrix rows "
            f"(threshold {ADMIN_SHARE_THRESHOLD:.0f}%)"
        )


def main() -> int:
    args = parse_args()
    fieldnames, matrix_rows = load_csv(args.matrix)
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in fieldnames]

    print(f"RBAC matrix validation — {args.today.isoformat()}")
    print(f"Matrix: {args.matrix.name} ({len(matrix_rows)} rows)")

    structural_errors = []
    if missing_columns:
        structural_errors.append("missing columns: " + ", ".join(missing_columns))

    matrix_errors, metrics = validate_matrix(matrix_rows, args.today)
    all_matrix_errors = structural_errors + matrix_errors
    print_matrix_section(all_matrix_errors, metrics)

    fail_count = len(all_matrix_errors)
    warn_count = 0

    if args.actual:
        actual_fields, actual_rows = load_csv(args.actual)
        required_actual = {
            "user",
            "subject_type",
            "role_name",
            "system",
            "environment",
            "access_level",
            "last_used_days",
            "expires_at",
        }
        missing_actual = sorted(required_actual.difference(actual_fields))
        if missing_actual:
            print("FAIL actual access export missing columns: " + ", ".join(missing_actual))
            fail_count += 1
        else:
            sod_path = args.sod or args.matrix.with_name("sod-conflicts.csv")
            conflicts = load_conflicts(sod_path)
            drift_errors, drift_warnings = validate_drift(matrix_rows, actual_rows, conflicts, args.today)
            print(f"Actual access: {args.actual.name} ({len(actual_rows)} grants)")
            print("Drift findings:")
            if not drift_errors and not drift_warnings:
                print("PASS no drift detected")
            for error in drift_errors:
                print(f"FAIL {error}")
            for warning in drift_warnings:
                print(f"WARN {warning}")
            fail_count += len(drift_errors)
            warn_count += len(drift_warnings)

    status = "FAIL" if fail_count else "PASS"
    print(f"Result: {status} — {fail_count} failed checks, {warn_count} warnings")
    return 1 if fail_count else 0


if __name__ == "__main__":
    sys.exit(main())
