"""SQLite model and helpers for the Incident entity.

All catalog columns (category, status, origin, branch) have CHECK constraints
enforced at the database level.
"""

import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

# ── Ensure the shared package is importable ──────────────────────
_SHARED_PATH = Path(__file__).resolve(
).parents[5] / "packages" / "shared" / "python"
if str(_SHARED_PATH) not in sys.path:
    sys.path.insert(0, str(_SHARED_PATH))

from healthcore_shared.catalogs import (  # noqa: E402
    MODEL_BRANCHES,
    MODEL_CATEGORIES,
    MODEL_ORIGINS,
    MODEL_STATUSES,
    STATUS_TRANSITIONS,
    validate_incident_field,
)

# ── Database path ─────────────────────────────────────────────────
DB_DIR = Path(__file__).resolve().parents[3]  # services/api
DB_PATH = DB_DIR / "incidents.db"


def _build_check(field: str, values: tuple[str, ...]) -> str:
    """Build a CHECK constraint string like:  CHECK(category IN ('a','b','c'))"""
    escaped = "', '".join(values)
    return f"CHECK({field} IN ('{escaped}'))"


_CATEGORIES_CHECK = _build_check("category", MODEL_CATEGORIES)
_STATUSES_CHECK = _build_check("status", MODEL_STATUSES)
_ORIGINS_CHECK = _build_check("origin", MODEL_ORIGINS)
_BRANCHES_CHECK = _build_check("branch", MODEL_BRANCHES)

CREATE_INCIDENTS_TABLE = f"""
CREATE TABLE IF NOT EXISTS incidents (
    id              TEXT    PRIMARY KEY,
    title           TEXT    NOT NULL,
    description     TEXT    NOT NULL DEFAULT '',
    category        TEXT    NOT NULL {_CATEGORIES_CHECK},
    status          TEXT    NOT NULL {_STATUSES_CHECK},
    origin          TEXT    NOT NULL {_ORIGINS_CHECK},
    branch          TEXT    NOT NULL {_BRANCHES_CHECK},
    created_at      TEXT    NOT NULL,
    updated_at      TEXT    NOT NULL
);
"""


def get_connection() -> sqlite3.Connection:
    """Return a connection to the incidents database.

    Foreign-key enforcement and row-factory are configured once per call
    because SQLite connections are not thread-safe across concurrent
    requests in FastAPI.
    """
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db() -> None:
    """Create the incidents table if it does not exist."""
    conn = get_connection()
    try:
        conn.execute(CREATE_INCIDENTS_TABLE)
        conn.commit()
    finally:
        conn.close()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


# ── Row → dict helpers ────────────────────────────────────────────

def _row_to_dict(row: sqlite3.Row) -> dict:
    return dict(row)


def _rows_to_list(rows: list[sqlite3.Row]) -> list[dict]:
    return [dict(r) for r in rows]
