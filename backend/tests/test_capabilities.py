from fastapi.testclient import TestClient


def _headers(token: str, org_id: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "X-Organization-Id": org_id}


def test_predict_and_anomalies(client: TestClient, register) -> None:
    account = register(email="cap-predict@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    response = client.post(
        "/api/v1/capabilities/predict",
        headers=headers,
        json={"values": [10, 10, 10, 10, 10, 10, 10, 1000], "horizon": 2},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["forecast"]) == 2
    assert body["trend"] in {"up", "down", "flat"}
    assert 7 in body["anomaly_indices"]


def test_public_sandbox_has_no_auth_but_is_bounded(client: TestClient) -> None:
    response = client.post(
        "/api/v1/capabilities/sandbox/public", json={"values": [1, 2, 3, 4]}
    )
    assert response.status_code == 200, response.text
    assert response.json()["mean"] == 2.5
    too_many = client.post(
        "/api/v1/capabilities/sandbox/public", json={"values": list(range(200))}
    )
    assert too_many.status_code == 422


def test_knowledge_crud_search_and_marketplace_install(
    client: TestClient, register
) -> None:
    account = register(email="cap-knowledge@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    created = client.post(
        "/api/v1/knowledge",
        headers=headers,
        json={
            "title": "Procédure de clôture mensuelle",
            "body": "Vérifier les KPI puis valider le rapport.",
            "tags": ["finance", "process"],
        },
    )
    assert created.status_code == 201, created.text
    article = created.json()

    found = client.get("/api/v1/knowledge?q=clôture", headers=headers)
    assert found.status_code == 200
    assert found.json()["total"] == 1

    updated = client.patch(
        f"/api/v1/knowledge/{article['id']}",
        headers=headers,
        json={"status": "published"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "published"

    catalog = client.get("/api/v1/marketplace", headers=headers)
    assert catalog.status_code == 200
    assert catalog.json()
    item_id = catalog.json()[0]["id"]
    installed = client.post(
        f"/api/v1/marketplace/{item_id}/install", headers=headers
    )
    assert installed.status_code == 201, installed.text
    assert installed.json()["status"] == "draft"
    assert len(installed.json()["steps"]) >= 1


def test_connectors_and_activity(client: TestClient, register) -> None:
    account = register(email="cap-connectors@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    created = client.post(
        "/api/v1/connectors",
        headers=headers,
        json={
            "name": "Webhook compta",
            "kind": "webhook",
            "config": {"url": "https://example.com/hook"},
        },
    )
    assert created.status_code == 201, created.text
    connector = created.json()
    assert connector["status"] == "active"

    listed = client.get("/api/v1/connectors", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    disabled = client.patch(
        f"/api/v1/connectors/{connector['id']}",
        headers=headers,
        json={"status": "disabled"},
    )
    assert disabled.status_code == 200
    assert disabled.json()["status"] == "disabled"

    activity = client.get("/api/v1/activity", headers=headers)
    assert activity.status_code == 200
    actions = [event["action"] for event in activity.json()["items"]]
    assert "connector.create" in actions


def test_connector_test_blocks_private_target(client: TestClient, register) -> None:
    account = register(email="cap-connector-private@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    created = client.post(
        "/api/v1/connectors",
        headers=headers,
        json={
            "name": "Interne",
            "kind": "http",
            "config": {"url": "http://127.0.0.1:8000/health"},
        },
    )
    assert created.status_code == 201, created.text
    connector_id = created.json()["id"]

    result = client.post(f"/api/v1/connectors/{connector_id}/test", headers=headers)
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["ok"] is False
    assert body["error"]
    assert "autoris" in body["error"].lower() or "priv" in body["error"].lower()


def test_connector_test_rejects_non_http_kind(client: TestClient, register) -> None:
    account = register(email="cap-connector-csv@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    created = client.post(
        "/api/v1/connectors",
        headers=headers,
        json={"name": "CSV local", "kind": "csv", "config": {}},
    )
    assert created.status_code == 201, created.text
    connector_id = created.json()["id"]

    result = client.post(f"/api/v1/connectors/{connector_id}/test", headers=headers)
    assert result.status_code == 400, result.text
