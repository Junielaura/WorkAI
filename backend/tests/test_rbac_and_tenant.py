from fastapi.testclient import TestClient


def _headers(token: str, org_id: str | None = None) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {token}"}
    if org_id:
        headers["X-Organization-Id"] = org_id
    return headers


def test_tenant_isolation_blocks_foreign_org(client: TestClient, register) -> None:
    owner_a = register(email="a@example.com", organization_name="Org A")
    owner_b = register(email="b@example.com", organization_name="Org B")

    # B tries to read A's organization through the header -> forbidden.
    response = client.get(
        "/api/v1/organizations/current",
        headers=_headers(owner_b["access_token"], owner_a["organization_id"]),
    )
    assert response.status_code == 403

    # B's own org is accessible.
    own = client.get(
        "/api/v1/organizations/current",
        headers=_headers(owner_b["access_token"], owner_b["organization_id"]),
    )
    assert own.status_code == 200
    assert own.json()["id"] == owner_b["organization_id"]


def test_owner_can_list_members(client: TestClient, register) -> None:
    data = register(email="owner2@example.com")
    response = client.get(
        "/api/v1/organizations/current/members",
        headers=_headers(data["access_token"], data["organization_id"]),
    )
    assert response.status_code == 200
    members = response.json()
    assert len(members) == 1
    assert members[0]["email"] == "owner2@example.com"
    assert members[0]["role"] == "owner"


def test_reader_role_is_denied_member_listing(client: TestClient, register) -> None:
    owner = register(email="owner3@example.com", organization_name="Team 3")
    reader = register(email="reader3@example.com", organization_name="Reader Home")

    added = client.post(
        "/api/v1/organizations/current/members",
        headers=_headers(owner["access_token"], owner["organization_id"]),
        json={"email": "reader3@example.com", "role": "reader"},
    )
    assert added.status_code == 201, added.text

    # Reader can read the org...
    org = client.get(
        "/api/v1/organizations/current",
        headers=_headers(reader["access_token"], owner["organization_id"]),
    )
    assert org.status_code == 200

    # ...but cannot list members (missing member:read).
    members = client.get(
        "/api/v1/organizations/current/members",
        headers=_headers(reader["access_token"], owner["organization_id"]),
    )
    assert members.status_code == 403


def test_header_required_when_multiple_orgs(client: TestClient, register) -> None:
    data = register(email="multi@example.com", organization_name="First")
    created = client.post(
        "/api/v1/organizations",
        headers=_headers(data["access_token"]),
        json={"name": "Second"},
    )
    assert created.status_code == 201

    response = client.get("/api/v1/organizations/current", headers=_headers(data["access_token"]))
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "app_error"

    # Selecting the second organization works.
    second_id = created.json()["id"]
    selected = client.get(
        "/api/v1/organizations/current",
        headers=_headers(data["access_token"], second_id),
    )
    assert selected.status_code == 200
    assert selected.json()["id"] == second_id
