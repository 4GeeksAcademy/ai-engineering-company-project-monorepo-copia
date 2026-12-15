"""Tests para GET /users, GET /users/{id}, PUT /users/{id}.
"""


class TestUsersHappyPath:
    """Operaciones exitosas sobre usuarios."""

    def test_admin_lista_usuarios_contiene_usuario_creado(self, client, seed_user):
        """Admin lista usuarios → 200 y aparece el usuario creado."""
        user = seed_user()
        admin = seed_user(email="admin@hc.com", role="admin")
        resp_login = client.post(
            "/auth/login",
            data={"username": admin["email"], "password": admin["password"]},
        )
        headers = {"Authorization": f"Bearer {resp_login.json()['access_token']}"}

        resp = client.get("/users", headers=headers)
        assert resp.status_code == 200
        emails = [u["email"] for u in resp.json()]
        assert user["email"] in emails
        assert admin["email"] in emails

    def test_usuario_actualiza_su_full_name(self, client, seed_user, auth_headers):
        """Usuario actualiza su propio full_name (PUT /users/{su_id}) → 200 y persiste."""
        user = seed_user()
        headers = auth_headers(user=user)
        nuevo_nombre = "Nombre Actualizado"
        resp = client.put(
            f"/users/{user['id']}",
            json={"full_name": nuevo_nombre},
            headers=headers,
        )
        assert resp.status_code == 200
        assert resp.json()["full_name"] == nuevo_nombre

        # Verificar que persiste en BD
        from app.auth.users import get_user_by_id
        updated = get_user_by_id(user["id"])
        assert updated["full_name"] == nuevo_nombre

    def test_admin_cambia_rol_a_manager(self, client, seed_user):
        """Admin cambia el rol de otro usuario a 'manager' → 200."""
        user = seed_user()
        admin = seed_user(email="admin@hc.com", role="admin")
        resp_login = client.post(
            "/auth/login",
            data={"username": admin["email"], "password": admin["password"]},
        )
        headers = {"Authorization": f"Bearer {resp_login.json()['access_token']}"}

        resp = client.put(
            f"/users/{user['id']}",
            json={"role": "manager"},
            headers=headers,
        )
        assert resp.status_code == 200
        assert resp.json()["role"] == "manager"

    def test_usuario_ve_su_propio_perfil_por_id(self, client, seed_user, auth_headers):
        """Usuario normal hace GET /users/{su_id} con su propio token → 200
        y el body tiene su id, email y role correctos."""
        user = seed_user()
        headers = auth_headers(user=user)

        resp = client.get(f"/users/{user['id']}", headers=headers)
        assert resp.status_code == 200
        body = resp.json()
        assert body["id"] == user["id"]
        assert body["email"] == user["email"]
        assert body["role"] == user["role"]

    def test_admin_ve_perfil_de_otro_usuario_por_id(self, client, seed_user):
        """Admin hace GET /users/{otro_id} → 200 y ve los datos del otro usuario."""
        user = seed_user(email="user@hc.com")
        admin = seed_user(email="admin@hc.com", role="admin")
        resp_login = client.post(
            "/auth/login",
            data={"username": admin["email"], "password": admin["password"]},
        )
        headers = {"Authorization": f"Bearer {resp_login.json()['access_token']}"}

        resp = client.get(f"/users/{user['id']}", headers=headers)
        assert resp.status_code == 200
        body = resp.json()
        assert body["id"] == user["id"]
        assert body["email"] == user["email"]
        assert body["role"] == user["role"]


class TestUsersBoundary:
    """Casos límite: IDs inexistentes."""

    def test_get_usuario_inexistente_devuelve_404(self, client, seed_user):
        """GET /users/{id} con id que no existe (como admin) → 404."""
        admin = seed_user(role="admin")
        resp_login = client.post(
            "/auth/login",
            data={"username": admin["email"], "password": admin["password"]},
        )
        headers = {"Authorization": f"Bearer {resp_login.json()['access_token']}"}

        resp = client.get("/users/99999", headers=headers)
        assert resp.status_code == 404

    def test_put_usuario_inexistente_devuelve_404(self, client, seed_user):
        """PUT /users/{id} sobre ID inexistente (como admin) → 404."""
        admin = seed_user(role="admin")
        resp_login = client.post(
            "/auth/login",
            data={"username": admin["email"], "password": admin["password"]},
        )
        headers = {"Authorization": f"Bearer {resp_login.json()['access_token']}"}

        resp = client.put(
            "/users/99999",
            json={"email": "nuevo@hc.com"},
            headers=headers,
        )
        assert resp.status_code == 404


class TestUsersFailure:
    """Modos de fallo: permisos y autenticación."""

    def test_usuario_normal_no_puede_listar_usuarios(self, client, seed_user, auth_headers):
        """Usuario normal (no admin) lista usuarios → 403."""
        user = seed_user()
        headers = auth_headers(user=user)
        resp = client.get("/users", headers=headers)
        assert resp.status_code == 403

    def test_usuario_normal_no_puede_ver_otro_usuario(self, client, seed_user, auth_headers):
        """Usuario normal consulta perfil de OTRO usuario → 403."""
        user1 = seed_user(email="user1@hc.com")
        user2 = seed_user(email="user2@hc.com")
        headers = auth_headers(user=user1)

        resp = client.get(f"/users/{user2['id']}", headers=headers)
        assert resp.status_code == 403

    def test_usuario_normal_no_puede_actualizar_otro_usuario(self, client, seed_user, auth_headers):
        """Usuario normal actualiza datos de OTRO usuario → 403."""
        user1 = seed_user(email="user1@hc.com")
        user2 = seed_user(email="user2@hc.com")
        headers = auth_headers(user=user1)

        resp = client.put(
            f"/users/{user2['id']}",
            json={"full_name": "Hacker"},
            headers=headers,
        )
        assert resp.status_code == 403

    def test_sin_token_listar_usuarios_devuelve_401(self, client):
        """Sin token en GET /users → 401."""
        resp = client.get("/users")
        assert resp.status_code == 401

    def test_escalada_de_privilegios_usuario_normal_intenta_ser_admin(self, client, seed_user, auth_headers):
        """⚠️ ESCALADA DE PRIVILEGIOS: usuario normal envía PUT /users/{su_id}
        con {"role": "admin"}.

        Comportamiento esperado: 403 (un usuario no-admin no debe poder
        cambiarse el rol a sí mismo).

        Comportamiento actual (BUG): 200 — el endpoint lo permite porque
        _ensure_self_or_admin() (app/auth/users_router.py línea 26) autoriza
        al propio usuario sin importar su rol, y UserUpdate (app/auth/schemas.py
        línea 34) incluye el campo 'role'. update_user() escribe el rol
        directamente en la BD.

        Impacto de seguridad: cualquier usuario registrado puede auto-promoverse
        a admin sin necesidad de permisos especiales, obteniendo control total
        sobre todos los endpoints restringidos a admin (listar usuarios,
        gestionar suppliers, etc.).

        ⚠️ Este test FALLARÁ hasta que se corrija el bug.
        """
        user = seed_user()  # role = "user"
        headers = auth_headers(user=user)

        resp = client.put(
            f"/users/{user['id']}",
            json={"role": "admin"},
            headers=headers,
        )
        assert resp.status_code == 403, (
            f"BUG DE SEGURIDAD: se esperaba 403, se obtuvo {resp.status_code}. "
            f"App actualizó el rol: {resp.json()}. "
            "Causa raíz: _ensure_self_or_admin() en app/auth/users_router.py línea 26 "
            "autoriza al propio usuario (current_user['id'] == target_user_id) sin "
            "validar su rol. Como UserUpdate incluye 'role' (schemas.py línea 34), "
            "update_user() lo escribe directamente. "
            "El usuario ahora tiene rol admin y puede hacer cualquier operación de admin."
        )