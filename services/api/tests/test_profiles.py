"""Tests para GET /profiles/me y PUT /profiles/me.

Verifica lectura y actualización del perfil del usuario autenticado,
incluyendo updates parciales, body vacío y perfil borrado.
"""
from app.auth.profiles import get_profile_by_user_id


class TestProfilesHappyPath:
    """Operaciones exitosas sobre el propio perfil."""

    def test_get_mi_perfil_devuelve_200_con_datos(self, client, seed_user, auth_headers):
        """GET /profiles/me → 200 con name/phone/address del usuario."""
        user = seed_user()
        headers = auth_headers(user=user)
        resp = client.get("/profiles/me", headers=headers)
        assert resp.status_code == 200
        body = resp.json()
        assert body["name"] == user["full_name"]
        # seed_user crea perfil sin phone ni address (por defecto None)
        assert "phone" in body
        assert "address" in body

    def test_put_actualiza_name_y_phone_persiste_en_bd(self, client, seed_user, auth_headers):
        """PUT /profiles/me actualiza name y phone → 200 y persiste en BD."""
        user = seed_user()
        headers = auth_headers(user=user)
        resp = client.put(
            "/profiles/me",
            json={"name": "Nuevo Nombre", "phone": "999888777"},
            headers=headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["name"] == "Nuevo Nombre"
        assert body["phone"] == "999888777"

        # Verificar persistencia en BD
        profile = get_profile_by_user_id(user["id"])
        assert profile["name"] == "Nuevo Nombre"
        assert profile["phone"] == "999888777"


class TestProfilesBoundary:
    """Casos límite: update parcial y body vacío."""

    def test_put_solo_phone_cambia_solo_phone(self, client, seed_user, auth_headers):
        """PUT /profiles/me solo con phone → 200 y name/address NO cambian."""
        user = seed_user()
        headers = auth_headers(user=user)

        # Establecer valores conocidos primero
        client.put(
            "/profiles/me",
            json={"name": "Original", "phone": "111", "address": "Calle Original"},
            headers=headers,
        )

        # Ahora actualizar solo phone
        resp = client.put(
            "/profiles/me",
            json={"phone": "222"},
            headers=headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["phone"] == "222"
        assert body["name"] == "Original"
        assert body["address"] == "Calle Original"

    def test_put_body_vacio_no_cambia_nada(self, client, seed_user, auth_headers):
        """PUT /profiles/me con body vacío {} → 200 y nada cambia."""
        user = seed_user()
        headers = auth_headers(user=user)

        # Establecer valores
        client.put(
            "/profiles/me",
            json={"name": "Fijo", "phone": "333"},
            headers=headers,
        )

        # Body vacío
        resp = client.put("/profiles/me", json={}, headers=headers)
        assert resp.status_code == 200
        body = resp.json()
        assert body["name"] == "Fijo"
        assert body["phone"] == "333"


class TestProfilesFailure:
    """Modos de fallo: sin token y perfil borrado."""

    def test_get_sin_token_devuelve_401(self, client):
        """GET /profiles/me sin token → 401."""
        resp = client.get("/profiles/me")
        assert resp.status_code == 401

    def test_put_sin_token_devuelve_401(self, client):
        """PUT /profiles/me sin token → 401."""
        resp = client.put("/profiles/me", json={"name": "X"})
        assert resp.status_code == 401

    def test_get_perfil_borrado_devuelve_404(self, client, seed_user, auth_headers):
        """Usuario cuyo perfil fue borrado de la BD → GET /profiles/me → 404."""
        user = seed_user()
        headers = auth_headers(user=user)

        # Borrar el perfil directamente de la BD
        from app.core.database import profiles_table
        from tinydb import Query
        profiles_table.remove(Query().user_id == user["id"])

        resp = client.get("/profiles/me", headers=headers)
        assert resp.status_code == 404

    def test_put_perfil_borrado_devuelve_404(self, client, seed_user, auth_headers):
        """PUT /profiles/me con perfil borrado de la BD → 404."""
        user = seed_user()
        headers = auth_headers(user=user)

        # Borrar el perfil directamente de la BD
        from app.core.database import profiles_table
        from tinydb import Query
        profiles_table.remove(Query().user_id == user["id"])

        resp = client.put(
            "/profiles/me",
            json={"name": "Nuevo"},
            headers=headers,
        )
        assert resp.status_code == 404