"""CRUD operations for the incidents database."""

import uuid
from typing import Optional

from api.incidents.db import (
    STATUS_TRANSITIONS,
    _row_to_dict,
    _rows_to_list,
    get_connection,
    now_utc,
    validate_incident_field,
)
from healthcore_shared.catalogs import (
    MODEL_BRANCHES,
    MODEL_CATEGORIES,
    MODEL_ORIGINS,
    MODEL_STATUSES,
)


def _generate_id() -> str:
    """Generate a unique incident ID like HC-2F2E6A8."""
    return "HC-" + uuid.uuid4().hex[:7].upper()


def create_incident(
    title: str,
    description: str,
    category: str,
    status: str,
    origin: str,
    branch: str,
) -> dict:
    """Insert a new incident with an auto-generated ID. Raises ValueError on constraint violation."""
    # Validate all catalog fields
    err = validate_incident_field("category", category)
    if err:
        raise ValueError(f"Invalid category: {err}")
    err = validate_incident_field("status", status)
    if err:
        raise ValueError(f"Invalid status: {err}")
    err = validate_incident_field("origin", origin)
    if err:
        raise ValueError(f"Invalid origin: {err}")
    err = validate_incident_field("branch", branch)
    if err:
        raise ValueError(f"Invalid branch: {err}")

    incident_id = _generate_id()
    ts = now_utc()
    conn = get_connection()
    try:
        conn.execute(
            """INSERT INTO incidents (id, title, description, category, status, origin, branch, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (incident_id, title, description,
             category, status, origin, branch, ts, ts),
        )
        conn.commit()
    except Exception:
        conn.close()
        raise

    # Fetch back
    try:
        row = conn.execute(
            "SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
        if row is None:
            raise RuntimeError("Insert succeeded but row not found")
        return _row_to_dict(row)
    finally:
        conn.close()


def get_incident(incident_id: str) -> Optional[dict]:
    """Fetch a single incident by id. Returns None if not found."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM incidents WHERE id = ?", (incident_id,)
        ).fetchone()
        return _row_to_dict(row) if row else None
    finally:
        conn.close()


def list_incidents(
    category: Optional[str] = None,
    status: Optional[str] = None,
    origin: Optional[str] = None,
    branch: Optional[str] = None,
    page: int = 1,
    per_page: int = 20,
) -> dict:
    """Return paginated, filtered list of incidents."""
    if page < 1:
        page = 1
    if per_page < 1:
        per_page = 20
    if per_page > 100:
        per_page = 100

    conditions: list[str] = []
    params: list[str] = []

    if category:
        conditions.append("category = ?")
        params.append(category)
    if status:
        conditions.append("status = ?")
        params.append(status)
    if origin:
        conditions.append("origin = ?")
        params.append(origin)
    if branch:
        conditions.append("branch = ?")
        params.append(branch)

    where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""

    conn = get_connection()
    try:
        # Count total matching
        total = conn.execute(
            f"SELECT COUNT(*) as cnt FROM incidents{where_clause}", params
        ).fetchone()["cnt"]

        total_pages = max(1, (total + per_page - 1) // per_page)
        offset = (page - 1) * per_page

        rows = conn.execute(
            f"SELECT * FROM incidents{where_clause} ORDER BY created_at DESC LIMIT ? OFFSET ?",
            params + [per_page, offset],
        ).fetchall()

        return {
            "items": _rows_to_list(rows),
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": total_pages,
        }
    finally:
        conn.close()


def get_summary() -> dict:
    """Return aggregate statistics for all incidents.
    Every catalog value is guaranteed to appear in the output (with 0 if no incidents match).
    """
    conn = get_connection()
    try:
        total = conn.execute(
            "SELECT COUNT(*) as cnt FROM incidents").fetchone()["cnt"]

        by_status_raw = {
            r["status"]: r["cnt"]
            for r in conn.execute(
                "SELECT status, COUNT(*) as cnt FROM incidents GROUP BY status"
            ).fetchall()
        }
        by_category_raw = {
            r["category"]: r["cnt"]
            for r in conn.execute(
                "SELECT category, COUNT(*) as cnt FROM incidents GROUP BY category"
            ).fetchall()
        }
        by_origin_raw = {
            r["origin"]: r["cnt"]
            for r in conn.execute(
                "SELECT origin, COUNT(*) as cnt FROM incidents GROUP BY origin"
            ).fetchall()
        }
        by_branch_raw = {
            r["branch"]: r["cnt"]
            for r in conn.execute(
                "SELECT branch, COUNT(*) as cnt FROM incidents GROUP BY branch"
            ).fetchall()
        }

        # Zero-fill all catalog values so every key appears even when DB is empty
        by_status = {s: by_status_raw.get(s, 0) for s in MODEL_STATUSES}
        by_category = {c: by_category_raw.get(c, 0) for c in MODEL_CATEGORIES}
        by_origin = {o: by_origin_raw.get(o, 0) for o in MODEL_ORIGINS}
        by_branch = {b: by_branch_raw.get(b, 0) for b in MODEL_BRANCHES}

        return {
            "total": total,
            "by_status": by_status,
            "by_category": by_category,
            "by_origin": by_origin,
            "by_branch": by_branch,
        }
    finally:
        conn.close()


def update_incident_status(incident_id: str, new_status: str) -> Optional[dict]:
    """Update the status of an incident. Validates transition. Returns updated row or None."""
    err = validate_incident_field("status", new_status)
    if err:
        raise ValueError(f"Invalid status: {err}")

    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM incidents WHERE id = ?", (incident_id,)
        ).fetchone()
        if row is None:
            return None

        current_status = row["status"]
        allowed = STATUS_TRANSITIONS.get(current_status, ())
        if new_status not in allowed:
            raise ValueError(
                f"Cannot transition from '{current_status}' to '{new_status}'. "
                f"Allowed transitions from '{current_status}': {', '.join(allowed) if allowed else 'none'}"
            )

        ts = now_utc()
        conn.execute(
            "UPDATE incidents SET status = ?, updated_at = ? WHERE id = ?",
            (new_status, ts, incident_id),
        )
        conn.commit()

        updated = conn.execute(
            "SELECT * FROM incidents WHERE id = ?", (incident_id,)
        ).fetchone()
        return _row_to_dict(updated)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
