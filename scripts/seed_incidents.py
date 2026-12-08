#!/usr/bin/env python3
"""Seed the incidents database from the official CSV.

Usage:
    python scripts/seed_incidents.py

Idempotent: loads a snapshot of (title, created_at) existing in the DB at
startup and skips rows whose (title, created_at) match any existing pair.
Two rows with the same description+date in the CSV WILL both be inserted
on the first run because the snapshot is collected *before* any insert.
"""

import sys
from datetime import datetime, timezone
from pathlib import Path

# ── Paths must be set up BEFORE any project imports ───────────────
_REPO_ROOT = Path(__file__).resolve().parent.parent
for _p in (_REPO_ROOT / "packages" / "shared" / "python", _REPO_ROOT / "services" / "api" / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

# Now project imports are safe
from api.incidents.db import (  # noqa: E402
    DB_PATH,
    get_connection,
    init_db,
    now_utc,
)
from healthcore_shared import (  # noqa: E402
    _clean,
    _row_violations,
    CLINIC_COUNTRY,
    INVALID_RULES,
)

# ── CSV path ──────────────────────────────────────────────────────
CSV_PATH = _REPO_ROOT / "scripts" / "incidents-healthcore.csv"


# ── CSV-to-model mappers ──────────────────────────────────────────
# All mappings are readonly, no key can fall through without a default.

CATEGORY_MAP: dict[str, str] = {
    "APPOINTMENT": "patient_experience",
    "BILLING": "billing_error",
    "CLINICAL_CARE": "patient_experience",
    "ACCESSIBILITY": "patient_experience",
    "ADMINISTRATIVE": "other",
}

STATUS_MAP: dict[str, str] = {
    "OPEN": "open",
    "CLOSED": "resolved",
    "DISCARDED": "discarded",
}

BRANCH_MAP: dict[str, str] = {
    "US-TX-01": "central",
    "US-TX-02": "austin_north",
    "US-TX-03": "houston_med_center",
    "US-FL-01": "miami_brickell",
    "US-FL-02": "orlando_east",
    "US-FL-03": "tampa_bay",
    "US-GA-01": "atlanta_midtown",
    "US-GA-02": "atlanta_midtown",
    "US-GA-03": "savannah",
    "UK-LON-01": "london_city",
    "UK-LON-02": "london_west",
    "UK-MAN-01": "manchester_central",
}


def parse_date(date_str: str) -> str:
    """Convert YYYY-MM-DD to UTC midnight ISO format."""
    dt = datetime.strptime(date_str.strip(), "%Y-%m-%d")
    return dt.replace(tzinfo=timezone.utc).isoformat()


def truncate_description(text: str, max_len: int = 120) -> str:
    """Truncate to fit in the title field."""
    cleaned = text.strip()
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 3].rstrip() + "..."


def main() -> int:
    # ── 1. Ensure DB exists ───────────────────────────────────────
    init_db()

    # ── 2. Read existing snapshot for idempotency ─────────────────
    conn = get_connection()
    try:
        existing_rows = conn.execute(
            "SELECT title, created_at FROM incidents"
        ).fetchall()
    except Exception:
        existing_rows = []
    existing_pairs: set[tuple[str, str]] = {
        (row["title"], row["created_at"]) for row in existing_rows
    }
    print(f"Existing incidents in DB: {len(existing_pairs)}")

    # ── 3. Parse CSV ──────────────────────────────────────────────
    import csv
    import io

    try:
        text = CSV_PATH.read_bytes().decode("utf-8-sig")
    except FileNotFoundError:
        print(f"ERROR: CSV not found at {CSV_PATH}")
        return 1

    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    rows = list(reader)

    total = len(rows)
    invalid_count = 0
    skipped_count = 0
    inserted_count = 0
    invalid_rules_seen: dict[str, int] = {rule: 0 for rule in INVALID_RULES}
    invalid_rules_seen.update({"unknown_status": 0, "malformed_row": 0})
    rule_labels = {
        "missing_clinic_id": "Invalid or missing clinic_id",
        "country_mismatch": "Country/clinic mismatch",
        "missing_category": "Invalid or missing category",
        "empty_description": "Empty description",
        "missing_patient_id": "Missing patient_id",
        "closed_without_score": "Closed case, no score",
        "score_out_of_range": "Score out of range",
        "unknown_status": "Invalid or missing status",
        "malformed_row": "Malformed row",
    }

    for row in rows:
        # Skip truly empty rows
        if all(
            value is None or not str(value).strip()
            for value in row.values()
        ):
            total -= 1  # don't count blank lines
            continue

        violations = _row_violations(row)
        if violations:
            invalid_count += 1
            for v in violations:
                invalid_rules_seen[v] = invalid_rules_seen.get(v, 0) + 1
            continue

        # ── Map fields ────────────────────────────────────────────
        csv_category = _clean(row["category"])
        csv_status = _clean(row["status"])
        clinic_id = _clean(row["clinic_id"])

        category = CATEGORY_MAP[csv_category]
        status = STATUS_MAP[csv_status]
        branch = BRANCH_MAP.get(clinic_id, "central")
        origin = "customer"
        title = truncate_description(_clean(row.get("description", "")))
        created_at = parse_date(_clean(row["date"]))
        updated_at = now_utc()

        # ── Idempotency check ─────────────────────────────────────
        pair = (title, created_at)
        if pair in existing_pairs:
            skipped_count += 1
            continue

        # ── Insert ────────────────────────────────────────────────
        incident_id = _clean(row["incident_id"])
        conn.execute(
            """INSERT INTO incidents
               (id, title, description, category, status, origin, branch, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                incident_id,
                title,
                _clean(row.get("description", "")),
                category,
                status,
                origin,
                branch,
                created_at,
                updated_at,
            ),
        )
        inserted_count += 1

    conn.commit()

    # ── 4. Report ─────────────────────────────────────────────────
    print(f"\nTotal records in CSV:       {total}")
    print(f"  Valid records:            {total - invalid_count}")
    print(f"  Invalid records:          {invalid_count}")
    print(f"  Skipped (already in DB):  {skipped_count}")
    print(f"  Inserted:                 {inserted_count}")
    print()

    if invalid_count:
        print("Invalid records breakdown:")
        for rule in INVALID_RULES:
            count = invalid_rules_seen.get(rule, 0)
            print(f"  {rule_labels[rule]}: {count}")
        for extra in ("unknown_status", "malformed_row"):
            count = invalid_rules_seen.get(extra, 0)
            if count:
                print(f"  {rule_labels[extra]}: {count}")

    # ── 5. Summary counts (should match briefing) ─────────────────
    print("\n── Summary of inserted records ──")
    status_counts = conn.execute(
        "SELECT status, COUNT(*) as cnt FROM incidents GROUP BY status"
    ).fetchall()
    print("Status:")
    for sc in status_counts:
        print(f"  {sc['status']}: {sc['cnt']}")

    category_counts = conn.execute(
        "SELECT category, COUNT(*) as cnt FROM incidents GROUP BY category"
    ).fetchall()
    print("Category:")
    for cc in category_counts:
        print(f"  {cc['category']}: {cc['cnt']}")

    total_in_db = conn.execute(
        "SELECT COUNT(*) as cnt FROM incidents"
    ).fetchone()["cnt"]
    print(f"\nTotal incidents in DB: {total_in_db}")

    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
