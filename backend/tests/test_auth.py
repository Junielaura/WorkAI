from fastapi.testclient import TestClient


def _auth(token: str, org_id: str | None = None) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {token}"}
    if org_id:
        headers["X-Organization-Id"] = org_id
    return headers


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_register_creates_owner_and_org(client: TestClient, register) -> None:
    data = register()
    assert data["role"] == "owner"
    assert data["token_type"] == "bearer"
    assert data["access_token"]


def test_duplicate_email_conflict(client: TestClient, register) -> None:
    register(email="dup@example.com")
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "dup@example.com",
            "password": "Password123!",
            "full_name": "Dup",
            "organization_name": "Other",
        },
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


def test_login_and_me(client: TestClient, register) -> None:
    data = register(email="login@example.com")
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "login@example.com", "password": "Password123!"},
    )
    assert response.status_code == 200
    tokens = response.json()

    me = client.get(
        "/api/v1/users/me", headers=_auth(tokens["access_token"], data["organization_id"])
    )
    assert me.status_code == 200
    body = me.json()
    assert body["user"]["email"] == "login@example.com"
    assert len(body["memberships"]) == 1
    assert body["memberships"][0]["role"] == "owner"


def test_login_wrong_password(client: TestClient, register) -> None:
    register(email="wrong@example.com")
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "wrong@example.com", "password": "bad-password"},
    )
    assert response.status_code == 401


def test_refresh_rotation_and_revocation(client: TestClient, register) -> None:
    data = register(email="refresh@example.com")
    first_refresh = data["refresh_token"]

    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": first_refresh})
    assert refreshed.status_code == 200
    new_tokens = refreshed.json()
    assert new_tokens["refresh_token"] != first_refresh

    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": first_refresh})
    assert reused.status_code == 401


def test_logout_revokes_refresh(client: TestClient, register) -> None:
    data = register(email="logout@example.com")
    refresh_token = data["refresh_token"]
    resp = client.post("/api/v1/auth/logout", json={"refresh_token": refresh_token})
    assert resp.status_code == 204
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert refreshed.status_code == 401


def test_me_requires_token(client: TestClient) -> None:
    response = client.get("/api/v1/users/me")
    assert response.status_code == 401


def test_update_me_profile_updates_name_and_email(client: TestClient, register) -> None:
    data = register(email="profile@example.com")
    headers = _auth(data["access_token"], data["organization_id"])

    response = client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"full_name": "  Amina Benali  ", "email": "Amina.Profile@Example.com"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["user"]["full_name"] == "Amina Benali"
    assert body["user"]["email"] == "amina.profile@example.com"
    assert body["memberships"][0]["role"] == "owner"

    me = client.get("/api/v1/users/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["full_name"] == "Amina Benali"
    assert me.json()["user"]["email"] == "amina.profile@example.com"

    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": "profile@example.com", "password": "Password123!"},
    )
    assert old_login.status_code == 401
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "amina.profile@example.com", "password": "Password123!"},
    )
    assert new_login.status_code == 200


def test_update_me_adds_missing_full_name(client: TestClient) -> None:
    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "noname@example.com",
            "password": "Password123!",
            "organization_name": "Sans Nom",
        },
    )
    assert register_response.status_code == 201, register_response.text
    data = register_response.json()
    headers = _auth(data["access_token"], data["organization_id"])

    response = client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"full_name": "Nouveau Profil"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["user"]["full_name"] == "Nouveau Profil"
    assert response.json()["user"]["email"] == "noname@example.com"


def test_update_me_rejects_duplicate_email(client: TestClient, register) -> None:
    register(email="first@example.com")
    second = register(email="second@example.com")
    response = client.patch(
        "/api/v1/users/me",
        headers=_auth(second["access_token"], second["organization_id"]),
        json={"email": "FIRST@example.com"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


def test_update_me_validates_payload_and_auth(client: TestClient, register) -> None:
    data = register(email="validate@example.com")
    headers = _auth(data["access_token"], data["organization_id"])

    invalid_email = client.patch(
        "/api/v1/users/me", headers=headers, json={"email": "not-an-email"}
    )
    assert invalid_email.status_code == 422

    too_long_name = client.patch(
        "/api/v1/users/me", headers=headers, json={"full_name": "x" * 256}
    )
    assert too_long_name.status_code == 422

    unauthenticated = client.patch("/api/v1/users/me", json={"full_name": "Anonyme"})
    assert unauthenticated.status_code == 401
