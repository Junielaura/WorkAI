from fastapi.testclient import TestClient


def _headers(token: str, org_id: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "X-Organization-Id": org_id}


def test_public_plans_are_published(client: TestClient) -> None:
    response = client.get("/api/v1/plans/public")
    assert response.status_code == 200, response.text
    plans = response.json()
    codes = [plan["code"] for plan in plans]
    assert codes == ["free", "premium", "business"]
    free = plans[0]
    assert free["price_monthly"] == 0
    assert free["features"]
    assert all(feature["key"] for feature in free["features"])


def test_registration_assigns_free_plan(client: TestClient, register) -> None:
    account = register(email="billing-free@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    response = client.get("/api/v1/billing/subscription", headers=headers)
    assert response.status_code == 200, response.text
    subscription = response.json()
    assert subscription["status"] == "active"
    assert subscription["plan"]["code"] == "free"
    assert subscription["plan"]["price_monthly"] == 0


def test_usage_summary_plan_change_and_credits(client: TestClient, register) -> None:
    account = register(email="billing-usage@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    usage = client.get("/api/v1/billing/usage", headers=headers)
    assert usage.status_code == 200, usage.text
    body = usage.json()
    assert body["plan"]["code"] == "free"
    assert body["credits"]["balance"] == 100
    documents = next(item for item in body["features"] if item["key"] == "documents")
    assert documents["used"] == 0
    assert documents["limit"] == 50

    consumed = client.post(
        "/api/v1/billing/credits/consume",
        headers=headers,
        json={"amount": 25, "reason": "Test de consommation"},
    )
    assert consumed.status_code == 200, consumed.text
    assert consumed.json()["balance"] == 75

    too_much = client.post(
        "/api/v1/billing/credits/consume",
        headers=headers,
        json={"amount": 10_000, "reason": "Trop"},
    )
    assert too_much.status_code == 400

    changed = client.post(
        "/api/v1/billing/change-plan",
        headers=headers,
        json={"plan_code": "premium"},
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["plan"]["code"] == "premium"

    # After plan change, usage should reflect premium limits
    usage_after = client.get("/api/v1/billing/usage", headers=headers)
    assert usage_after.status_code == 200, usage_after.text
    body_after = usage_after.json()
    assert body_after["plan"]["code"] == "premium"
    # Premium has 5000 ai_credits limit
    ai_credits = next(
        item for item in body_after["features"] if item["key"] == "ai_credits"
    )
    assert ai_credits["limit"] == 5000
    assert ai_credits["remaining"] == 5000  # no consumption yet

    transactions = client.get(
        "/api/v1/billing/credits/transactions", headers=headers
    )
    assert transactions.status_code == 200
    assert len(transactions.json()) == 1
    assert transactions.json()[0]["amount"] == -25


def test_change_plan_to_business(client: TestClient, register) -> None:
    account = register(email="billing-business@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    # Change from free to business
    changed = client.post(
        "/api/v1/billing/change-plan",
        headers=headers,
        json={"plan_code": "business"},
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["plan"]["code"] == "business"

    # Verify usage reflects business plan
    usage = client.get("/api/v1/billing/usage", headers=headers)
    assert usage.status_code == 200, usage.text
    body = usage.json()
    assert body["plan"]["code"] == "business"
    ai_credits = next(
        item for item in body["features"] if item["key"] == "ai_credits"
    )
    # Business has None limit for ai_credits (unlimited)
    assert ai_credits["limit"] is None


def test_insufficient_credits(client: TestClient, register) -> None:
    account = register(email="billing-insufficient@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    # Consume the initial 100 credits
    client.post(
        "/api/v1/billing/credits/consume",
        headers=headers,
        json={"amount": 100, "reason": "initial"},
    )

    # Try to consume more than available
    result = client.post(
        "/api/v1/billing/credits/consume",
        headers=headers,
        json={"amount": 1, "reason": "more"},
    )
    assert result.status_code == 400


def test_change_plan_nonexistent_org(client: TestClient) -> None:
    # No organization context - should fail with 401 or similar
    response = client.post(
        "/api/v1/billing/change-plan",
        json={"plan_code": "premium"},
    )
    assert response.status_code in (401, 403)


def test_change_plan_unauthorized_plan(client: TestClient, register) -> None:
    account = register(email="billing-unauthorized@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    # Try to change to non-existent plan
    result = client.post(
        "/api/v1/billing/change-plan",
        headers=headers,
        json={"plan_code": "nonexistent"},
    )
    assert result.status_code == 400