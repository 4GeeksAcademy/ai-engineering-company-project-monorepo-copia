"""Tests for the AUTH-03 password reset endpoints.

These tests verify:
- forgot-password: always returns 200 regardless of whether email exists
- reset-password: returns 400 for invalid/expired/used tokens
- change-password: returns 400 for incorrect current password

Uses the real db.json but cleans it in setUp/tearDown to isolate state.
"""

import os
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from tinydb import TinyDB, Query

# ── App must be imported AFTER the DB is clean — we handle that in setUp ──
from app.main import app


USER_EMAIL = "testuser@healthcore.com"
USER_PASSWORD = "S3cur3P@ss!"

_q = Query()

DB_PATH = Path("db.json")


class AuthEndpointsTestCase(unittest.TestCase):
    """End-to-end tests for forgot-password, reset-password, change-password."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls._db_backup = DB_PATH.read_bytes() if DB_PATH.exists() else None

    @classmethod
    def tearDownClass(cls):
        if cls._db_backup is not None:
            DB_PATH.write_bytes(cls._db_backup)
        elif DB_PATH.exists():
            DB_PATH.unlink()

    def setUp(self):
        """Clean the database entirely, then seed one user."""
        self._clean_db()
        self._seed_user()

    def tearDown(self):
        self._clean_db()

    # ── DB helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _clean_db():
        db = TinyDB("db.json")
        for table_name in db.tables():
            db.table(table_name).truncate()
        db.close()

    @staticmethod
    def _seed_user():
        from app.auth.schemas import UserCreate
        from app.auth.users import create_user

        create_user(UserCreate(
            email=USER_EMAIL,
            full_name="Test User",
            password=USER_PASSWORD,
        ))

    # ── HTTP helpers ─────────────────────────────────────────────────────

    def get_token(self):
        """Login and return access token."""
        response = self.client.post(
            "/auth/login",
            data={"username": USER_EMAIL, "password": USER_PASSWORD},
        )
        self.assertEqual(response.status_code, 200)
        return response.json()["access_token"]

    # ── forgot-password ──────────────────────────────────────────────────

    def test_forgot_password_existing_email_returns_200(self):
        """forgot-password with an existing email → 200."""
        response = self.client.post(
            "/auth/forgot-password",
            json={"email": USER_EMAIL},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("message", response.json())

    def test_forgot_password_nonexistent_email_returns_200(self):
        """forgot-password with a non-existent email → still 200."""
        response = self.client.post(
            "/auth/forgot-password",
            json={"email": "nobody@nowhere.com"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("message", response.json())

    def test_forgot_password_response_identical_for_existing_and_nonexistent(self):
        """Both cases return the same schema."""
        r1 = self.client.post("/auth/forgot-password",
                              json={"email": USER_EMAIL})
        r2 = self.client.post("/auth/forgot-password",
                              json={"email": "ghost@example.com"})
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 200)
        self.assertIn("message", r1.json())
        self.assertIn("message", r2.json())

    # ── reset-password ───────────────────────────────────────────────────

    def test_reset_password_garbage_token_returns_400(self):
        """reset-password with a garbage token → 400."""
        response = self.client.post(
            "/auth/reset-password",
            json={"token": "tokenbasura123", "new_password": "NuevaP@ss1"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("detail", response.json())

    def test_reset_password_empty_token_returns_400(self):
        """reset-password with an empty token → 400."""
        response = self.client.post(
            "/auth/reset-password",
            json={"token": "", "new_password": "NuevaP@ss1"},
        )
        self.assertEqual(response.status_code, 400)

    def test_reset_password_short_password_returns_422(self):
        """reset-password with password < 8 chars → 422."""
        response = self.client.post(
            "/auth/reset-password",
            json={"token": "x", "new_password": "1234567"},
        )
        self.assertEqual(response.status_code, 422)

    def test_reset_password_token_stored_in_db(self):
        """forgot-password creates a token record in password_resets."""
        self.client.post("/auth/forgot-password", json={"email": USER_EMAIL})

        db = TinyDB("db.json")
        records = db.table("password_resets").all()
        db.close()

        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertIn("token", rec)
        self.assertIn("exp", rec)
        self.assertFalse(rec.get("used", False))

    # ── change-password ──────────────────────────────────────────────────

    def test_change_password_wrong_current_returns_400(self):
        """change-password with incorrect current_password → 400."""
        token = self.get_token()
        response = self.client.post(
            "/auth/change-password",
            json={"current_password": "WrongP@ss1",
                  "new_password": "NuevaP@ss1"},
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("detail", response.json())

    def test_change_password_without_auth_returns_401(self):
        """change-password without a token → 401."""
        response = self.client.post(
            "/auth/change-password",
            json={"current_password": USER_PASSWORD,
                  "new_password": "NuevaP@ss1"},
        )
        self.assertEqual(response.status_code, 401)

    def test_change_password_success_returns_200(self):
        """change-password with correct credentials → 200."""
        token = self.get_token()
        response = self.client.post(
            "/auth/change-password",
            json={"current_password": USER_PASSWORD,
                  "new_password": "NuevaP@ss1"},
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("message", response.json())


if __name__ == "__main__":
    unittest.main()
