"""Tests for the Hito 5 inventory endpoints.

Covers 7 scenarios:
1. Login + GET /inventory/products → 200 with correct current_stock (all 6)
2. No token → 401
3. Stock exceeded → 400 with exact message + stock unchanged
4. Invalid consumption_type → 422
5. Valid consumption → 201 + stock decreases
6. Valid inbound → 201 + stock increases
7. Duplicate SKU → 409

Uses an isolated SQLite database (test_inventory.db) and cleans both
TinyDB (db.json) and the inventory DB in setUp/tearDown.
"""

import os
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from sqlmodel import SQLModel, Session
from tinydb import TinyDB

# ── Set test database BEFORE importing app ──────────────────────────────
os.environ["DATABASE_URL"] = "sqlite:///test_inventory.db"

from app.main import app
from app.core.database import engine
from app.models import MedicalSupply, SupplyDelivery, SupplyConsumption

USER_EMAIL = "test@healthcore.com"
USER_PASSWORD = "S3cur3P@ss!"


class InventoryTestCase(unittest.TestCase):
    """End-to-end tests for /inventory endpoints."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        """Clean both DBs, seed a user and basic inventory data."""
        self._clean_tinydb()
        self._clean_sqlite()
        self._seed_user()
        self._seed_inventory()
        self.token = self._get_token()

    def tearDown(self):
        self._clean_tinydb()
        self._clean_sqlite()

    # ── DB helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _clean_tinydb():
        db = TinyDB("db.json")
        for table_name in db.tables():
            db.table(table_name).truncate()
        db.close()

    @staticmethod
    def _clean_sqlite():
        SQLModel.metadata.drop_all(engine)

    @staticmethod
    def _seed_user():
        from app.auth.schemas import UserCreate
        from app.auth.users import create_user

        create_user(UserCreate(
            email=USER_EMAIL,
            password=USER_PASSWORD,
            full_name="Test User",
        ))

    @staticmethod
    def _seed_inventory():
        """Create tables and seed 6 supplies with deliveries and consumptions.

        Expected stocks after seeding:
          id=1 (Guantes de nitrilo)        : 100 - 40         = 60
          id=2 (Mascarilla quirúrgica)     :  50 - 20         = 30
          id=3 (Apósito adhesivo)          :  30 - 10         = 20
          id=4 (Test rápido estreptococo)  :  60 -  0         = 60
          id=5 (Tiras reactivas glucemia)  :  50 - 50         =  0
          id=6 (Solución salina)           : 100 - (60+20)    = 20
        """
        SQLModel.metadata.create_all(engine)
        with Session(engine) as session:
            supplies = [
                MedicalSupply(
                    name="Guantes de nitrilo (caja de 100)",
                    sku="HCR-PPE-001",
                    category="ppe", unit="box", country="US",
                ),
                MedicalSupply(
                    name="Mascarilla quirúrgica (pack de 50)",
                    sku="HCR-PPE-002",
                    category="ppe", unit="pack", country="UK",
                ),
                MedicalSupply(
                    name="Apósito adhesivo para heridas",
                    sku="HCR-WND-001",
                    category="wound_care", unit="box", country="US",
                ),
                MedicalSupply(
                    name="Test rápido de estreptococo",
                    sku="HCR-DIAG-001",
                    category="diagnostics", unit="unit", country="US",
                ),
                MedicalSupply(
                    name="Tiras reactivas glucemia (50)",
                    sku="HCR-DIAG-002",
                    category="diagnostics", unit="box", country="UK",
                ),
                MedicalSupply(
                    name="Solución salina 0,9% 500ml",
                    sku="HCR-MED-001",
                    category="medications", unit="vial", country="US",
                ),
            ]
            session.add_all(supplies)
            session.commit()

            deliveries = [
                SupplyDelivery(supply_id=1, quantity=100,
                               vendor_name="3M Health", clinic_id=1,
                               user_uuid="seed-uuid"),
                SupplyDelivery(supply_id=2, quantity=50,
                               vendor_name="MedSupply Co", clinic_id=2,
                               user_uuid="seed-uuid"),
                SupplyDelivery(supply_id=3, quantity=30,
                               vendor_name="WoundCare Inc", clinic_id=1,
                               user_uuid="seed-uuid"),
                SupplyDelivery(supply_id=4, quantity=60,
                               vendor_name="Diagnostics Pro", clinic_id=3,
                               user_uuid="seed-uuid"),
                SupplyDelivery(supply_id=5, quantity=50,
                               vendor_name="Glucometers Ltd", clinic_id=2,
                               user_uuid="seed-uuid"),
                SupplyDelivery(supply_id=6, quantity=100,
                               vendor_name="Saline Solutions", clinic_id=1,
                               user_uuid="seed-uuid"),
            ]
            session.add_all(deliveries)
            session.commit()

            consumptions = [
                SupplyConsumption(supply_id=1, quantity=40,
                                  consumption_type="clinical_use", clinic_id=1,
                                  user_uuid="seed-uuid"),
                SupplyConsumption(supply_id=2, quantity=20,
                                  consumption_type="clinical_use", clinic_id=2,
                                  user_uuid="seed-uuid"),
                SupplyConsumption(supply_id=3, quantity=10,
                                  consumption_type="clinical_use", clinic_id=1,
                                  user_uuid="seed-uuid"),
                SupplyConsumption(supply_id=5, quantity=50,
                                  consumption_type="expiry_waste", clinic_id=2,
                                  user_uuid="seed-uuid"),
                SupplyConsumption(supply_id=6, quantity=60,
                                  consumption_type="clinical_use", clinic_id=1,
                                  user_uuid="seed-uuid"),
                SupplyConsumption(supply_id=6, quantity=20,
                                  consumption_type="expiry_waste", clinic_id=1,
                                  user_uuid="seed-uuid"),
            ]
            session.add_all(consumptions)
            session.commit()

    # ── HTTP helpers ─────────────────────────────────────────────────────

    def _get_token(self):
        response = self.client.post(
            "/auth/login",
            data={"username": USER_EMAIL, "password": USER_PASSWORD},
        )
        self.assertEqual(response.status_code, 200)
        return response.json()["access_token"]

    def _auth_header(self):
        return {"Authorization": f"Bearer {self.token}"}

    # ── Tests ────────────────────────────────────────────────────────────

    # ── 1. List products with stock ──────────────────────────────────────

    def test_list_products_returns_all_with_correct_stock(self):
        """GET /inventory/products → 200, returns 6 supplies with stock."""
        response = self.client.get("/inventory/products",
                                   headers=self._auth_header())
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data), 6)

        expected = {1: 60, 2: 30, 3: 20, 4: 60, 5: 0, 6: 20}
        for supply in data:
            self.assertEqual(
                supply["current_stock"], expected[supply["id"]],
                f"Stock mismatch for {supply['name']} (id={supply['id']}): "
                f"expected {expected[supply['id']]}, got {supply['current_stock']}",
            )

        # Also verify product names match the corrected accents
        names = {s["id"]: s["name"] for s in data}
        self.assertEqual(names[2], "Mascarilla quirúrgica (pack de 50)")
        self.assertEqual(names[3], "Apósito adhesivo para heridas")
        self.assertEqual(names[4], "Test rápido de estreptococo")
        self.assertEqual(names[6], "Solución salina 0,9% 500ml")

    # ── 2. No token → 401 ───────────────────────────────────────────────

    def test_no_token_returns_401(self):
        """GET /inventory/products without token → 401."""
        response = self.client.get("/inventory/products")
        self.assertEqual(response.status_code, 401)

    # ── 3. Stock exceeded → 400 + message + stock unchanged ──────────────

    def test_outbound_exceeding_stock_returns_400_and_stock_unchanged(self):
        """POST /inventory/orders/outbound with quantity > stock → 400."""
        # Get stock before
        before = self.client.get("/inventory/products",
                                 headers=self._auth_header()).json()
        stock_before = next(s["current_stock"] for s in before if s["id"] == 4)

        # Attempt to consume more than available (stock=20)
        response = self.client.post(
            "/inventory/orders/outbound",
            headers=self._auth_header(),
            json={
                "supply_id": 4,
                "quantity": 99,
                "consumption_type": "clinical_use",
                "clinic_id": 1,
            },
        )
        self.assertEqual(response.status_code, 400)
        detail = response.json()["detail"]
        self.assertIn("Insufficient stock", detail)
        self.assertIn("Test rápido de estreptococo", detail)
        self.assertIn("Available: 60", detail)
        self.assertIn("requested: 99", detail)

        # Verify stock unchanged
        after = self.client.get("/inventory/products",
                                headers=self._auth_header()).json()
        stock_after = next(s["current_stock"] for s in after if s["id"] == 4)
        self.assertEqual(stock_after, stock_before,
                         "Stock should not change after a failed outbound order")

    # ── 4. Invalid consumption_type → 422 ────────────────────────────────

    def test_invalid_consumption_type_returns_422(self):
        """POST /inventory/orders/outbound with bad consumption_type → 422."""
        response = self.client.post(
            "/inventory/orders/outbound",
            headers=self._auth_header(),
            json={
                "supply_id": 1,
                "quantity": 1,
                "consumption_type": "invalid_value",
                "clinic_id": 1,
            },
        )
        self.assertEqual(response.status_code, 422)

    # ── 5. Valid consumption → 201 + stock decreases ─────────────────────

    def test_valid_consumption_returns_201_and_decreases_stock(self):
        """POST /inventory/orders/outbound with valid data → 201, stock down."""
        # Get stock before
        before = self.client.get("/inventory/products",
                                 headers=self._auth_header()).json()
        stock_before = next(s["current_stock"] for s in before if s["id"] == 1)

        # Consume 5 units
        response = self.client.post(
            "/inventory/orders/outbound",
            headers=self._auth_header(),
            json={
                "supply_id": 1,
                "quantity": 5,
                "consumption_type": "clinical_use",
                "clinic_id": 1,
            },
        )
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["supply_id"], 1)
        self.assertEqual(data["quantity"], 5)
        self.assertEqual(data["consumption_type"], "clinical_use")
        self.assertEqual(data["clinic_id"], 1)
        self.assertIn("user_uuid", data)
        self.assertIn("created_at", data)

        # Verify stock decreased
        after = self.client.get("/inventory/products",
                                headers=self._auth_header()).json()
        stock_after = next(s["current_stock"] for s in after if s["id"] == 1)
        self.assertEqual(stock_after, stock_before - 5)

    # ── 6. Valid inbound → 201 + stock increases ─────────────────────────

    def test_valid_inbound_returns_201_and_increases_stock(self):
        """POST /inventory/orders/inbound with valid data → 201, stock up."""
        # Get stock before
        before = self.client.get("/inventory/products",
                                 headers=self._auth_header()).json()
        stock_before = next(s["current_stock"] for s in before if s["id"] == 3)

        # Deliver 50 units
        response = self.client.post(
            "/inventory/orders/inbound",
            headers=self._auth_header(),
            json={
                "supply_id": 3,
                "quantity": 50,
                "vendor_name": "Test Vendor Inc",
                "clinic_id": 1,
            },
        )
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["supply_id"], 3)
        self.assertEqual(data["quantity"], 50)
        self.assertEqual(data["vendor_name"], "Test Vendor Inc")
        self.assertEqual(data["clinic_id"], 1)
        self.assertIn("user_uuid", data)
        self.assertIn("created_at", data)

        # Verify stock increased
        after = self.client.get("/inventory/products",
                                headers=self._auth_header()).json()
        stock_after = next(s["current_stock"] for s in after if s["id"] == 3)
        self.assertEqual(stock_after, stock_before + 50)

    # ── 7. Duplicate SKU → 409 ──────────────────────────────────────────

    def test_duplicate_sku_returns_409(self):
        """POST /inventory/products with existing SKU → 409."""
        response = self.client.post(
            "/inventory/products",
            headers=self._auth_header(),
            json={
                "name": "Duplicate Product",
                "sku": "HCR-PPE-001",
                "category": "ppe",
                "unit": "box",
                "country": "US",
            },
        )
        self.assertEqual(response.status_code, 409)
        self.assertIn("already exists", response.json()["detail"])

    # ── Bonus: 404 for non-existent supply in outbound ───────────────────

    def test_outbound_nonexistent_supply_returns_404(self):
        """POST /inventory/orders/outbound with bad supply_id → 404."""
        response = self.client.post(
            "/inventory/orders/outbound",
            headers=self._auth_header(),
            json={
                "supply_id": 999,
                "quantity": 1,
                "consumption_type": "clinical_use",
                "clinic_id": 1,
            },
        )
        self.assertEqual(response.status_code, 404)

    # ── Bonus: 404 for non-existent supply in inbound ────────────────────

    def test_inbound_nonexistent_supply_returns_404(self):
        """POST /inventory/orders/inbound with bad supply_id → 404."""
        response = self.client.post(
            "/inventory/orders/inbound",
            headers=self._auth_header(),
            json={
                "supply_id": 999,
                "quantity": 1,
                "vendor_name": "Ghost",
                "clinic_id": 1,
            },
        )
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
