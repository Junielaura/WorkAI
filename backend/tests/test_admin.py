import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.modules.billing.models import Invoice, Payment


def _headers(token: str, org_id: str | None = None) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {token}"}
    if org_id:
        headers["X-Organization-Id"] = org_id
    return headers


def _add_role_member(client: TestClient, owner: dict, email: str, role: str) -> dict:
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Member",
            "organization_name": f"Home {email}",
        },
    )
    assert registered.status_code == 201, registered.text
    added = client.post(
        "/api/v1/organizations/current/members",
        headers=_headers(owner["access_token"], owner["organization_id"]),
        json={"email": email, "role": role},
    )
    assert added.status_code == 201, added.text
    return registered.json()


def test_admin_access_allows_owner_and_admin_and_blocks_other_roles(
    client: TestClient, register
) -> None:
    owner = register(email="admin-owner@example.com", organization_name="Admin Org")
    admin = _add_role_member(client, owner, "admin-member@example.com", "admin")
    collaborator = _add_role_member(
        client, owner, "collab-member@example.com", "collaborator"
    )
    reader = _add_role_member(client, owner, "reader-member@example.com", "reader")

    owner_plans = client.get(
        "/api/v1/admin/plans",
        headers=_headers(owner["access_token"], owner["organization_id"]),
    )
    assert owner_plans.status_code == 200, owner_plans.text
    admin_plans = client.get(
        "/api/v1/admin/plans",
        headers=_headers(admin["access_token"], owner["organization_id"]),
    )
    assert admin_plans.status_code == 200, admin_plans.text

    for member in (collaborator, reader):
        denied = client.get(
            "/api/v1/admin/plans",
            headers=_headers(member["access_token"], owner["organization_id"]),
        )
        assert denied.status_code == 403
        audit_denied = client.get(
            "/api/v1/admin/audit-logs",
            headers=_headers(member["access_token"], owner["organization_id"]),
        )
        assert audit_denied.status_code == 403
        invoice_denied = client.get(
            "/api/v1/admin/invoices",
            headers=_headers(member["access_token"], owner["organization_id"]),
        )
        assert invoice_denied.status_code == 403


def test_admin_plan_management_and_non_retroactive_subscription_snapshot(
    client: TestClient, register
) -> None:
    account = register(email="plan-admin@example.com", organization_name="Plan Org")
    headers = _headers(account["access_token"], account["organization_id"])

    plans = client.get("/api/v1/admin/plans", headers=headers)
    assert plans.status_code == 200, plans.text
    by_code = {plan["code"]: plan for plan in plans.json()}
    assert {"free", "premium", "business"} <= set(by_code)
    free = by_code["free"]
    assert free["subscriber_count"] >= 1
    assert free["features"]

    free_documents = next(
        feature for feature in free["features"] if feature["key"] == "documents"
    )
    assert free_documents["limit_value"] == 50

    updated_features = [
        {
            "key": "documents",
            "label": "Documents limités",
            "limit_value": 5,
            "unit": "documents",
            "sort_order": 0,
        },
        {
            "key": "ai_credits",
            "label": "Crédits IA",
            "limit_value": 50,
            "unit": "crédits",
            "sort_order": 1,
        },
    ]
    updated = client.patch(
        f"/api/v1/admin/plans/{free['id']}",
        headers=headers,
        json={
            "name": "Free modifié",
            "description": "Nouvelle description",
            "price_monthly": 9.0,
            "currency": "EUR",
            "is_public": True,
            "is_active": True,
            "sort_order": 0,
            "features": updated_features,
        },
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["name"] == "Free modifié"
    assert next(f for f in body["features"] if f["key"] == "documents")["limit_value"] == 5

    # Existing subscriber keeps the snapshot captured when it was assigned.
    current_subscription = client.get("/api/v1/admin/subscription", headers=headers)
    assert current_subscription.status_code == 200, current_subscription.text
    snapshot = current_subscription.json()["plan_snapshot"]
    assert snapshot["name"] == "Free"
    snapshot_documents = next(
        feature for feature in snapshot["features"] if feature["key"] == "documents"
    )
    assert snapshot_documents["limit_value"] == 50

    usage = client.get("/api/v1/billing/usage", headers=headers)
    assert usage.status_code == 200, usage.text
    usage_documents = next(
        feature for feature in usage.json()["features"] if feature["key"] == "documents"
    )
    assert usage_documents["limit"] == 50

    # New organizations get the edited plan definition.
    late = register(email="late-plan@example.com", organization_name="Late Org")
    late_headers = _headers(late["access_token"], late["organization_id"])
    late_usage = client.get("/api/v1/billing/usage", headers=late_headers)
    assert late_usage.status_code == 200, late_usage.text
    late_documents = next(
        feature
        for feature in late_usage.json()["features"]
        if feature["key"] == "documents"
    )
    assert late_documents["limit"] == 5

    # Creating a plan, then assigning it to the organization snapshots it.
    created = client.post(
        "/api/v1/admin/plans",
        headers=headers,
        json={
            "code": "enterprise",
            "name": "Enterprise",
            "description": "Offre sur mesure",
            "price_monthly": 299.0,
            "currency": "EUR",
            "is_public": False,
            "is_active": True,
            "sort_order": 9,
            "features": [
                {
                    "key": "ai_credits",
                    "label": "Crédits IA",
                    "limit_value": 99999,
                    "unit": "crédits",
                    "sort_order": 0,
                }
            ],
        },
    )
    assert created.status_code == 201, created.text
    enterprise = created.json()
    assert enterprise["subscriber_count"] == 0

    duplicate = client.post(
        "/api/v1/admin/plans",
        headers=headers,
        json={
            "code": "enterprise",
            "name": "Doublon",
            "price_monthly": 1.0,
            "features": [],
        },
    )
    assert duplicate.status_code == 409

    assigned = client.put(
        "/api/v1/admin/subscription",
        headers=headers,
        json={"plan_code": "enterprise"},
    )
    assert assigned.status_code == 200, assigned.text
    assigned_body = assigned.json()
    assert assigned_body["plan"]["code"] == "enterprise"
    assert assigned_body["plan_snapshot"]["code"] == "enterprise"
    assignments = client.get(
        "/api/v1/admin/audit-logs?action=admin.subscription.assign", headers=headers
    )
    assert assignments.status_code == 200
    assert assignments.json()["total"] == 1

    # Editing the newly assigned plan afterwards does not alter this subscription.
    edited_enterprise = client.patch(
        f"/api/v1/admin/plans/{enterprise['id']}",
        headers=headers,
        json={"name": "Enterprise 2"},
    )
    assert edited_enterprise.status_code == 200, edited_enterprise.text
    after_edit = client.get("/api/v1/admin/subscription", headers=headers)
    assert after_edit.status_code == 200
    assert after_edit.json()["plan_snapshot"]["name"] == "Enterprise"
    usage = client.get("/api/v1/billing/usage", headers=headers)
    assert usage.status_code == 200
    assert usage.json()["plan"]["name"] == "Enterprise"
    ai = next(f for f in usage.json()["features"] if f["key"] == "ai_credits")
    assert ai["limit"] == 99999


def test_admin_audit_logs_filters_isolation_and_export(
    client: TestClient, register
) -> None:
    owner_a = register(email="audit-a@example.com", organization_name="Audit A")
    owner_b = register(email="audit-b@example.com", organization_name="Audit B")
    headers_a = _headers(owner_a["access_token"], owner_a["organization_id"])
    headers_b = _headers(owner_b["access_token"], owner_b["organization_id"])

    plans = client.get("/api/v1/admin/plans", headers=headers_a).json()
    premium = next(plan for plan in plans if plan["code"] == "premium")
    patched = client.patch(
        f"/api/v1/admin/plans/{premium['id']}",
        headers=headers_a,
        json={"description": "Description auditée"},
    )
    assert patched.status_code == 200, patched.text

    listed = client.get("/api/v1/admin/audit-logs?limit=10", headers=headers_a)
    assert listed.status_code == 200, listed.text
    payload = listed.json()
    assert payload["total"] >= 2
    assert any(item["action"] == "auth.register" for item in payload["items"])
    assert all("actor_email" in item for item in payload["items"])

    filtered = client.get(
        "/api/v1/admin/audit-logs?action=admin.plan.update&result=success",
        headers=headers_a,
    )
    assert filtered.status_code == 200, filtered.text
    filtered_body = filtered.json()
    assert filtered_body["total"] == 1
    item = filtered_body["items"][0]
    assert item["resource_type"] == "plan"
    assert item["resource_id"] == premium["id"]
    assert item["actor_email"] == "audit-a@example.com"
    assert item["meta"]["fields"]

    searched = client.get(
        "/api/v1/admin/audit-logs?q=plan", headers=headers_a
    )
    assert searched.status_code == 200
    assert searched.json()["total"] >= 1

    isolated = client.get("/api/v1/admin/audit-logs", headers=headers_b)
    assert isolated.status_code == 200
    assert not any(
        entry["action"] == "admin.plan.update" for entry in isolated.json()["items"]
    )

    exported = client.get("/api/v1/admin/audit-logs/export", headers=headers_a)
    assert exported.status_code == 200, exported.text
    assert exported.headers["content-type"].startswith("text/csv")
    assert "attachment" in exported.headers["content-disposition"]
    assert "admin.plan.update" in exported.text
    assert "actor_email" in exported.text.splitlines()[0]

    exported_json = client.get(
        "/api/v1/admin/audit-logs/export?format=json", headers=headers_a
    )
    assert exported_json.status_code == 200
    assert any(
        entry["action"] == "admin.plan.update" for entry in exported_json.json()
    )

    denied = client.get(
        "/api/v1/admin/audit-logs/export",
        headers=_headers(owner_b["access_token"], owner_a["organization_id"]),
    )
    assert denied.status_code == 403


def test_admin_invoices_list_detail_export_and_tenant_isolation(
    client: TestClient, register, db_session
) -> None:
    owner_a = register(email="invoice-a@example.com", organization_name="Invoice A")
    owner_b = register(email="invoice-b@example.com", organization_name="Invoice B")
    headers_a = _headers(owner_a["access_token"], owner_a["organization_id"])

    now = datetime.now(UTC)
    payment_a = Payment(
        organization_id=uuid.UUID(owner_a["organization_id"]),
        provider="mock",
        kind="plan_change",
        status="paid",
        reference="pay_admin_a",
        amount_cents=4900,
        currency="EUR",
        plan_code="premium",
        paid_at=now,
        meta={"plan_name": "Premium"},
    )
    payment_b = Payment(
        organization_id=uuid.UUID(owner_b["organization_id"]),
        provider="mock",
        kind="plan_change",
        status="paid",
        reference="pay_admin_b",
        amount_cents=14900,
        currency="EUR",
        plan_code="business",
        paid_at=now,
        meta={"plan_name": "Business"},
    )
    db_session.add_all([payment_a, payment_b])
    db_session.flush()
    invoice_a = Invoice(
        organization_id=payment_a.organization_id,
        payment_id=payment_a.id,
        provider="mock",
        number="INV-ADMIN-A",
        status="paid",
        amount_cents=4900,
        currency="EUR",
        description="Abonnement Premium",
        issued_at=now - timedelta(days=1),
        paid_at=now - timedelta(days=1),
        meta={"payment_reference": "pay_admin_a"},
    )
    invoice_b = Invoice(
        organization_id=payment_b.organization_id,
        payment_id=payment_b.id,
        provider="mock",
        number="INV-ADMIN-B",
        status="paid",
        amount_cents=14900,
        currency="EUR",
        description="Abonnement Business",
        issued_at=now,
        paid_at=now,
        meta={"payment_reference": "pay_admin_b"},
    )
    db_session.add_all([invoice_a, invoice_b])
    db_session.commit()
    invoice_a_id = str(invoice_a.id)
    invoice_b_id = str(invoice_b.id)

    listed = client.get("/api/v1/admin/invoices", headers=headers_a)
    assert listed.status_code == 200, listed.text
    body = listed.json()
    assert body["total"] == 1
    assert len(body["items"]) == 1
    item = body["items"][0]
    assert item["id"] == invoice_a_id
    assert item["number"] == "INV-ADMIN-A"
    assert item["amount_cents"] == 4900
    assert item["payment_reference"] == "pay_admin_a"
    assert item["payment_kind"] == "plan_change"
    assert item["plan_code"] == "premium"

    detail = client.get(f"/api/v1/admin/invoices/{invoice_a_id}", headers=headers_a)
    assert detail.status_code == 200, detail.text
    assert detail.json()["number"] == "INV-ADMIN-A"

    foreign = client.get(f"/api/v1/admin/invoices/{invoice_b_id}", headers=headers_a)
    assert foreign.status_code == 404

    filtered = client.get("/api/v1/admin/invoices?q=Premium", headers=headers_a)
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    none = client.get("/api/v1/admin/invoices?status=refunded", headers=headers_a)
    assert none.json()["total"] == 0

    exported = client.get("/api/v1/admin/invoices/export", headers=headers_a)
    assert exported.status_code == 200, exported.text
    assert exported.headers["content-type"].startswith("text/csv")
    assert "attachment" in exported.headers["content-disposition"]
    assert "INV-ADMIN-A" in exported.text
    assert "INV-ADMIN-B" not in exported.text

    exported_detail = client.get(
        f"/api/v1/admin/invoices/{invoice_a_id}/export?format=json",
        headers=headers_a,
    )
    assert exported_detail.status_code == 200
    assert exported_detail.json()["number"] == "INV-ADMIN-A"
    assert exported_detail.json()["payment_reference"] == "pay_admin_a"

    exported_detail_csv = client.get(
        f"/api/v1/admin/invoices/{invoice_a_id}/export", headers=headers_a
    )
    assert exported_detail_csv.status_code == 200
    assert "INV-ADMIN-A" in exported_detail_csv.text
    assert exported_detail_csv.headers["content-type"].startswith("text/csv")

    foreign_export = client.get(
        f"/api/v1/admin/invoices/{invoice_b_id}/export", headers=headers_a
    )
    assert foreign_export.status_code == 404
