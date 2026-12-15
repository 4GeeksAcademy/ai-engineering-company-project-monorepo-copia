"""Tests para app/incidents/router (POST /analyze, GET /results/export).

Objetivo API-042: ≥60 % de cobertura en el módulo app.incidents.
NO se toca código de producción.
"""

from pathlib import Path

import pytest
from fastapi import status
from jose import jwt

import app.incidents.router as incidents_router
from app.core.config import ALGORITHM, SECRET_KEY


OFFICIAL_CSV = Path(__file__).resolve(
).parents[3] / "scripts" / "incidents-healthcore.csv"


# ──────────────────────────────────────────────
# 1. Happy path
# ──────────────────────────────────────────────

class TestIncidentsHappyPath:
    """Ruta feliz: análisis del CSV oficial y exportación posterior."""

    def setup_method(self):
        """Resetea el estado global antes de cada test de esta clase."""
        incidents_router.latest_result = None

    def test_analisis_csv_oficial(
        self, client, auth_headers, seed_user
    ):
        """CSV oficial devuelve 200 con total=100, valid=94, invalid=6 y sin PAT-."""
        incidents_router.latest_result = None
        user = seed_user()
        headers = auth_headers(user=user)

        csv_bytes = OFFICIAL_CSV.read_bytes()
        response = client.post(
            "/api/incidents/analyze",
            files={"file": ("incidents.csv", csv_bytes, "text/csv")},
            headers=headers,
        )

        assert response.status_code == status.HTTP_200_OK, response.text
        data = response.json()
        assert data["total_records"] == 100
        assert data["valid_records"] == 94
        assert data["invalid_records"] == 6
        assert "PAT-" not in response.text


# ──────────────────────────────────────────────
# 2. Límite (boundary)
# ──────────────────────────────────────────────

class TestIncidentsBoundary:
    """Casos límite: extensión no válida y exportación sin análisis previo."""

    def setup_method(self):
        incidents_router.latest_result = None

    def test_txt_en_lugar_de_csv(
        self, client, auth_headers, seed_user
    ):
        """Subir un .txt en vez de .csv → 400."""
        incidents_router.latest_result = None
        user = seed_user()
        headers = auth_headers(user=user)

        response = client.post(
            "/api/incidents/analyze",
            files={"file": ("datos.txt", b"hola", "text/plain")},
            headers=headers,
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_exportar_sin_analizar(
        self, client, auth_headers, seed_user
    ):
        """GET /results/export sin análisis previo → 404."""
        incidents_router.latest_result = None
        user = seed_user()
        headers = auth_headers(user=user)

        response = client.get(
            "/api/incidents/results/export",
            headers=headers,
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert "Todavía no hay resultados" in response.json()["detail"]


# ──────────────────────────────────────────────
# 3. Fallo (failure)
# ──────────────────────────────────────────────

class TestIncidentsFailure:
    """Casos de error: autenticación, token caducado, petición sin fichero."""

    def setup_method(self):
        incidents_router.latest_result = None

    def test_sin_token_devuelve_401(
        self, client
    ):
        """POST /analyze sin token → 401."""
        response = client.post("/api/incidents/analyze")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_token_expirado_devuelve_401(
        self, client, seed_user
    ):
        """Token con exp en pasado → 401."""
        incidents_router.latest_result = None
        from datetime import datetime, timedelta, timezone

        user = seed_user()

        payload = {
            "sub": str(user["id"]),
            "exp": datetime.now(timezone.utc) - timedelta(hours=1),
        }
        expired_token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

        response = client.post(
            "/api/incidents/analyze",
            files={"file": ("incidents.csv", b"a,b,c\n1,2,3\n", "text/csv")},
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_sin_fichero_devuelve_400(
        self, client, auth_headers, seed_user
    ):
        """POST /analyze sin fichero → 400."""
        incidents_router.latest_result = None
        user = seed_user()
        headers = auth_headers(user=user)

        response = client.post(
            "/api/incidents/analyze",
            headers=headers,
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "Debes seleccionar un fichero" in response.json()["detail"]