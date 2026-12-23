import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from tinydb import TinyDB

# ── Root path & environment ──────────────────────────────────────
API_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(API_ROOT / ".env")

# ── TinyDB (legacy tables: suppliers, users, profiles, password_resets) ──
TINYDB_PATH = API_ROOT / "db.json"
_db = TinyDB(TINYDB_PATH)
suppliers_table = _db.table("suppliers")
users_table = _db.table("users")
profiles_table = _db.table("profiles")
password_resets_table = _db.table("password_resets")

# ── SQLAlchemy / PostgreSQL (Hito 5 — Inventory) ────────────────


def _build_database_url(raw: str | None) -> str:
    """Build a proper SQLAlchemy database URL from the raw DATABASE_URL.

    - Empty / None  -> SQLite local fallback (dev only), prints an ASCII
                       warning without arrows or accents to avoid
                       UnicodeEncodeError on misconfigured terminals.
    - postgresql:// -> postgresql+psycopg2://
    - Otherwise     -> returned unchanged (already has a driver like
                       +psycopg2, +asyncpg, etc.)
    """
    if not raw:
        msg = (
            "------------------------------------------------------------------------\n"
            "  AVISO: DATABASE_URL no configurada. Usando SQLite local como fallback\n"
            "  de desarrollo. Configura Supabase/PostgreSQL antes de entregar.\n"
            "------------------------------------------------------------------------"
        )
        print(msg, file=sys.stderr)
        return "sqlite:///healthcore_inventory.db"

    if raw.startswith("postgresql://"):
        return raw.replace("postgresql://", "postgresql+psycopg2://", 1)

    # Already has a driver -- return as-is
    return raw


DATABASE_URL = os.getenv("DATABASE_URL")
engine = create_engine(_build_database_url(DATABASE_URL), pool_pre_ping=True)


def get_db():
    """FastAPI dependency that yields a SQLAlchemy session.

    Use::

        from app.core.database import get_db
        from fastapi import Depends

        @router.get("/items")
        def list_items(db: Session = Depends(get_db)):
            ...
    """
    db_session = Session(engine)
    try:
        yield db_session
    finally:
        db_session.close()
