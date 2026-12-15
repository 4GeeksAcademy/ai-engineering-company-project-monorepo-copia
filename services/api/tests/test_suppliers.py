"""Tests para app/suppliers (POST, GET, GET{id}, PATCH, DELETE).

Objetivo API-042: ≥60 % de cobertura en el módulo app.suppliers.
NO se toca código de producción.
"""

import pytest
from fastapi import status


# ──────────────────────────────────────────────
# 1. Happy path
# ──────────────────────────────────────────────

class TestSuppliersHappyPath:
    """Ruta feliz: creación, consulta individual, listado con filtros."""

    VALID_SUPPLIER = {
        "name": "MediCorp USA",
        "country": "USA",
        "categories": ["medical_supplies", "pharmaceutical"],
        "monthly_rate": 15000.50,
        "currency": "USD",
        "status": "active",
        "compliance_agreement": "BAA",
        "contact_email": "ventas@medicorp.com",
    }

    def test_crear_y_obtener_por_id(
        self, client, auth_headers, seed_user
    ):
        """Creación exitosa (201) → GET por id devuelve los mismos datos."""
        user = seed_user()
        headers = auth_headers(user=user)

        # POST
        post_resp = client.post(
            "/suppliers", json=self.VALID_SUPPLIER, headers=headers)
        assert post_resp.status_code == status.HTTP_201_CREATED, post_resp.text
        created = post_resp.json()
        supplier_id = created["id"]

        # GET por id
        get_resp = client.get(f"/suppliers/{supplier_id}", headers=headers)
        assert get_resp.status_code == status.HTTP_200_OK
        assert get_resp.json()["name"] == self.VALID_SUPPLIER["name"]
        assert get_resp.json()["monthly_rate"] == self.VALID_SUPPLIER["monthly_rate"]
        assert get_resp.json()["country"] == "USA"

    def test_listar_con_filtros(
        self, client, auth_headers, seed_user
    ):
        """Creación de 3 proveedores (2 USA, 1 UK); listado con y sin filtros."""
        user = seed_user()
        headers = auth_headers(user=user)

        usa1 = client.post("/suppliers", json={
            "name": "USA Pharma",
            "country": "USA",
            "categories": ["pharmaceutical"],
            "monthly_rate": 10000,
            "currency": "USD",
            "status": "active",
        }, headers=headers)
        assert usa1.status_code == 201

        usa2 = client.post("/suppliers", json={
            "name": "MediSupply TX",
            "country": "USA",
            "categories": ["medical_supplies"],
            "monthly_rate": 8000,
            "currency": "USD",
            "status": "active",
        }, headers=headers)
        assert usa2.status_code == 201

        uk1 = client.post("/suppliers", json={
            "name": "UK Clinical",
            "country": "UK",
            "categories": ["clinical_software"],
            "monthly_rate": 5000,
            "currency": "GBP",
            "status": "active",
        }, headers=headers)
        assert uk1.status_code == 201

        # Sin filtros → 3 proveedores
        all_resp = client.get("/suppliers", headers=headers)
        assert all_resp.status_code == 200
        assert len(all_resp.json()) == 3

        # Filtro country=USA → 2
        usa_resp = client.get("/suppliers?country=USA", headers=headers)
        assert usa_resp.status_code == 200
        assert len(usa_resp.json()) == 2
        for s in usa_resp.json():
            assert s["country"] == "USA"

        # Filtro category=pharmaceutical → solo 1
        cat_resp = client.get(
            "/suppliers?category=pharmaceutical", headers=headers)
        assert cat_resp.status_code == 200
        assert len(cat_resp.json()) == 1


# ──────────────────────────────────────────────
# 2. Límite (boundary)
# ──────────────────────────────────────────────

class TestSuppliersBoundary:
    """Casos límite: valores frontera y validaciones de esquema."""

    def test_monthly_rate_minimo(
        self, client, auth_headers, seed_user
    ):
        """monthly_rate=0.01 (gt=0) debe ser aceptado."""
        user = seed_user()
        headers = auth_headers(user=user)

        resp = client.post("/suppliers", json={
            "name": "Cheap Supplier",
            "country": "USA",
            "categories": ["medical_supplies"],
            "monthly_rate": 0.01,
            "currency": "USD",
            "status": "active",
        }, headers=headers)
        assert resp.status_code == status.HTTP_201_CREATED, resp.text
        assert resp.json()["monthly_rate"] == 0.01

    def test_usa_con_currency_gbp_rechazado(
        self, client, auth_headers, seed_user
    ):
        """USA con currency=GBP → 422 (model_validator country-currency)."""
        user = seed_user()
        headers = auth_headers(user=user)

        resp = client.post("/suppliers", json={
            "name": "Bad Currency",
            "country": "USA",
            "categories": ["pharmaceutical"],
            "monthly_rate": 1000,
            "currency": "GBP",
            "status": "active",
        }, headers=headers)
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    def test_patch_rate_minimo(
        self, client, auth_headers, seed_user
    ):
        """PATCH /suppliers/{id}/rate con monthly_rate=0.01 → 200."""
        user = seed_user()
        headers = auth_headers(user=user)

        created = client.post("/suppliers", json={
            "name": "Rate Tester",
            "country": "USA",
            "categories": ["medical_supplies"],
            "monthly_rate": 5000,
            "currency": "USD",
            "status": "active",
        }, headers=headers).json()

        resp = client.patch(
            f"/suppliers/{created['id']}/rate",
            json={"monthly_rate": 0.01},
            headers=headers,
        )
        assert resp.status_code == status.HTTP_200_OK, resp.text
        assert resp.json()["monthly_rate"] == 0.01


# ──────────────────────────────────────────────
# 3. Fallo (failure)
# ──────────────────────────────────────────────

class TestSuppliersFailure:
    """Casos de error: autenticación, recursos inexistentes, campos inválidos."""

    @pytest.mark.parametrize("method,url", [
        ("post", "/suppliers"),
        ("get", "/suppliers"),
        ("get", "/suppliers/1"),
    ])
    def test_sin_token_devuelve_401(
        self, client, method, url
    ):
        """POST, GET list, GET id sin token → 401."""
        resp = getattr(client, method)(url)
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    def test_get_supplier_inexistente(
        self, client, auth_headers, seed_user
    ):
        """GET /suppliers/99999 → 404."""
        user = seed_user()
        headers = auth_headers(user=user)
        resp = client.get("/suppliers/99999", headers=headers)
        assert resp.status_code == status.HTTP_404_NOT_FOUND

    def test_delete_supplier_inexistente(
        self, client, auth_headers, seed_user
    ):
        """DELETE /suppliers/99999 → 404."""
        user = seed_user()
        headers = auth_headers(user=user)
        resp = client.delete("/suppliers/99999", headers=headers)
        assert resp.status_code == status.HTTP_404_NOT_FOUND

    def test_patch_campo_invalido_en_url_con_body_valido(
        self, client, auth_headers, seed_user
    ):
        """PATCH /suppliers/{id}/name con body RateUpdate válido → 400 (guarda de field)."""
        user = seed_user()
        headers = auth_headers(user=user)

        created = client.post("/suppliers", json={
            "name": "Valid Supplier",
            "country": "USA",
            "categories": ["medical_supplies"],
            "monthly_rate": 5000,
            "currency": "USD",
            "status": "active",
        }, headers=headers).json()

        resp = client.patch(
            f"/suppliers/{created['id']}/name",
            json={"monthly_rate": 9.99},
            headers=headers,
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert "Campo no válido" in resp.json()["detail"]

    def test_patch_status_con_body_rate_causa_error_de_tipo(
        self, client, auth_headers, seed_user
    ):
        """PATCH /suppliers/{id}/status con body RateUpdate → 400 (isinstance falla)."""
        user = seed_user()
        headers = auth_headers(user=user)

        created = client.post("/suppliers", json={
            "name": "Valid Supplier",
            "country": "USA",
            "categories": ["medical_supplies"],
            "monthly_rate": 5000,
            "currency": "USD",
            "status": "active",
        }, headers=headers).json()

        resp = client.patch(
            f"/suppliers/{created['id']}/status",
            json={"monthly_rate": 9.99},
            headers=headers,
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        assert "Body debe contener status" in resp.json()["detail"]

    def test_delete_y_luego_get_devuelve_404(
        self, client, auth_headers, seed_user
    ):
        """DELETE de proveedor existente → 204; luego GET → 404."""
        user = seed_user()
        headers = auth_headers(user=user)

        created = client.post("/suppliers", json={
            "name": "To Delete",
            "country": "USA",
            "categories": ["medical_supplies"],
            "monthly_rate": 3000,
            "currency": "USD",
            "status": "active",
        }, headers=headers).json()
        sid = created["id"]

        del_resp = client.delete(f"/suppliers/{sid}", headers=headers)
        assert del_resp.status_code == status.HTTP_204_NO_CONTENT

        get_resp = client.get(f"/suppliers/{sid}", headers=headers)
        assert get_resp.status_code == status.HTTP_404_NOT_FOUND