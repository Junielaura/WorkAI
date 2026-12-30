import uuid

from fastapi.testclient import TestClient

from app.modules.users.models import User


def _headers(token: str, org_id: str | None = None) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {token}"}
    if org_id:
        headers["X-Organization-Id"] = org_id
    return headers


def _listing_payload(**overrides: object) -> dict:
    payload = {
        "name": "Relance factures",
        "description": "Relance les clients en retard de paiement.",
        "category": "Finance",
        "steps": [
            {
                "type": "create_task",
                "config": {"title": "Relancer les factures", "priority": "high"},
            }
        ],
    }
    payload.update(overrides)
    return payload


def _make_platform_admin(db_session, user_id: str) -> None:
    user = db_session.get(User, uuid.UUID(user_id))
    assert user is not None
    user.is_platform_admin = True
    db_session.commit()


def test_catalog_seeds_persistent_defaults_and_supports_filters(
    client: TestClient, register
) -> None:
    account = register(email="market-catalog@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    first = client.get("/api/v1/marketplace", headers=headers)
    assert first.status_code == 200, first.text
    items = first.json()
    assert len(items) >= 3
    assert all(item["status"] == "published" for item in items)
    assert all(uuid.UUID(item["id"]) for item in items)

    second = client.get("/api/v1/marketplace", headers=headers)
    assert second.status_code == 200
    assert {item["id"] for item in second.json()} == {item["id"] for item in items}

    filtered = client.get("/api/v1/marketplace?q=factures", headers=headers)
    assert filtered.status_code == 200
    assert [item["name"] for item in filtered.json()] == ["Revue des factures"]

    by_category = client.get(
        "/api/v1/marketplace?category=Finance", headers=headers
    )
    assert by_category.status_code == 200
    assert [item["name"] for item in by_category.json()] == ["Revue des factures"]


def test_install_persists_installation_workflow_and_prevents_duplicates(
    client: TestClient, register
) -> None:
    first = register(email="market-install-a@example.com", organization_name="Org A")
    second = register(email="market-install-b@example.com", organization_name="Org B")
    headers_a = _headers(first["access_token"], first["organization_id"])
    headers_b = _headers(second["access_token"], second["organization_id"])

    item = client.get("/api/v1/marketplace", headers=headers_a).json()[0]
    installed = client.post(
        f"/api/v1/marketplace/{item['id']}/install", headers=headers_a
    )
    assert installed.status_code == 201, installed.text
    workflow = installed.json()
    assert workflow["status"] == "draft"
    assert workflow["steps"] == item["steps"]

    installations = client.get(
        "/api/v1/marketplace/installations", headers=headers_a
    )
    assert installations.status_code == 200, installations.text
    rows = installations.json()
    assert len(rows) == 1
    assert rows[0]["listing_id"] == item["id"]
    assert rows[0]["workflow_id"] == workflow["id"]

    duplicate = client.post(
        f"/api/v1/marketplace/{item['id']}/install", headers=headers_a
    )
    assert duplicate.status_code == 409

    workflows = client.get("/api/v1/workflows", headers=headers_a)
    assert workflows.status_code == 200
    assert len(workflows.json()) == 1

    other_installations = client.get(
        "/api/v1/marketplace/installations", headers=headers_b
    )
    assert other_installations.status_code == 200
    assert other_installations.json() == []

    activity = client.get("/api/v1/activity", headers=headers_a)
    assert activity.status_code == 200
    actions = [entry["action"] for entry in activity.json()["items"]]
    assert "marketplace.install" in actions


def test_author_draft_can_be_edited_submitted_and_is_tenant_isolated(
    client: TestClient, register
) -> None:
    owner = register(email="market-author@example.com", organization_name="Author Org")
    other = register(email="market-other@example.com", organization_name="Other Org")
    headers = _headers(owner["access_token"], owner["organization_id"])
    other_headers = _headers(other["access_token"], other["organization_id"])

    created = client.post(
        "/api/v1/marketplace/listings",
        headers=headers,
        json=_listing_payload(),
    )
    assert created.status_code == 201, created.text
    listing = created.json()
    assert listing["status"] == "draft"
    assert listing["version"] == 1
    assert listing["organization_id"] == owner["organization_id"]

    own = client.get("/api/v1/marketplace/listings", headers=headers)
    assert own.status_code == 200
    assert [item["id"] for item in own.json()] == [listing["id"]]

    hidden = client.get(
        f"/api/v1/marketplace/listings/{listing['id']}", headers=other_headers
    )
    assert hidden.status_code == 404
    other_list = client.get("/api/v1/marketplace/listings", headers=other_headers)
    assert other_list.status_code == 200
    assert other_list.json() == []

    foreign_patch = client.patch(
        f"/api/v1/marketplace/listings/{listing['id']}",
        headers=other_headers,
        json={"name": "Détournement"},
    )
    assert foreign_patch.status_code == 404

    invalid_update = client.patch(
        f"/api/v1/marketplace/listings/{listing['id']}",
        headers=headers,
        json={"steps": [{"type": "inconnu", "config": {}}]},
    )
    assert invalid_update.status_code == 200

    invalid_submit = client.post(
        f"/api/v1/marketplace/listings/{listing['id']}/submit", headers=headers
    )
    assert invalid_submit.status_code == 400
    still_draft = client.get(
        f"/api/v1/marketplace/listings/{listing['id']}", headers=headers
    )
    assert still_draft.json()["status"] == "draft"

    updated = client.patch(
        f"/api/v1/marketplace/listings/{listing['id']}",
        headers=headers,
        json={
            "name": "Relance factures clients",
            "steps": _listing_payload()["steps"],
        },
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Relance factures clients"

    submitted = client.post(
        f"/api/v1/marketplace/listings/{listing['id']}/submit", headers=headers
    )
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["status"] == "pending"
    assert submitted.json()["submitted_at"] is not None

    immutable = client.patch(
        f"/api/v1/marketplace/listings/{listing['id']}",
        headers=headers,
        json={"name": "Modification interdite"},
    )
    assert immutable.status_code == 400


def test_moderation_queue_is_platform_moderator_only_and_approval_publishes(
    client: TestClient, register, db_session
) -> None:
    author = register(
        email="market-mod-author@example.com", organization_name="Mod Author"
    )
    moderator = register(
        email="market-moderator@example.com", organization_name="Moderator Home"
    )
    author_headers = _headers(author["access_token"], author["organization_id"])
    moderator_headers = _headers(
        moderator["access_token"], moderator["organization_id"]
    )

    me_before = client.get("/api/v1/users/me", headers=moderator_headers)
    assert me_before.status_code == 200
    assert me_before.json()["user"]["is_platform_admin"] is False

    listing = client.post(
        "/api/v1/marketplace/listings",
        headers=author_headers,
        json=_listing_payload(name="Contrôle TVA"),
    ).json()
    submitted = client.post(
        f"/api/v1/marketplace/listings/{listing['id']}/submit",
        headers=author_headers,
    )
    assert submitted.status_code == 200

    denied_queue = client.get(
        "/api/v1/marketplace/moderation/queue", headers=moderator_headers
    )
    assert denied_queue.status_code == 403
    denied_approve = client.post(
        f"/api/v1/marketplace/moderation/{listing['id']}/approve",
        headers=moderator_headers,
    )
    assert denied_approve.status_code == 403

    _make_platform_admin(db_session, moderator["user_id"])
    me_after = client.get("/api/v1/users/me", headers=moderator_headers)
    assert me_after.json()["user"]["is_platform_admin"] is True

    queue = client.get(
        "/api/v1/marketplace/moderation/queue", headers=moderator_headers
    )
    assert queue.status_code == 200, queue.text
    assert [item["id"] for item in queue.json()] == [listing["id"]]

    approved = client.post(
        f"/api/v1/marketplace/moderation/{listing['id']}/approve",
        headers=moderator_headers,
    )
    assert approved.status_code == 200, approved.text
    approved_body = approved.json()
    assert approved_body["status"] == "approved"
    assert approved_body["reviewed_by"] == moderator["user_id"]
    assert approved_body["reviewed_at"] is not None

    not_catalog_yet = client.get(
        "/api/v1/marketplace?q=Contrôle TVA", headers=author_headers
    )
    assert not_catalog_yet.status_code == 200
    assert not_catalog_yet.json() == []

    published = client.post(
        f"/api/v1/marketplace/listings/{listing['id']}/publish",
        headers=author_headers,
    )
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "published"
    assert published.json()["published_at"] is not None

    catalog = client.get(
        "/api/v1/marketplace?q=Contrôle TVA", headers=author_headers
    )
    assert [item["id"] for item in catalog.json()] == [listing["id"]]

    new_version = client.post(
        f"/api/v1/marketplace/listings/{listing['id']}/new-version",
        headers=author_headers,
    )
    assert new_version.status_code == 201, new_version.text
    draft = new_version.json()
    assert draft["id"] != listing["id"]
    assert draft["version"] == 2
    assert draft["status"] == "draft"
    assert draft["previous_version_id"] == listing["id"]
    assert draft["published_at"] is None

    original = client.get(
        f"/api/v1/marketplace/listings/{listing['id']}", headers=author_headers
    )
    assert original.json()["status"] == "published"

    activity = client.get("/api/v1/activity", headers=author_headers)
    actions = {entry["action"] for entry in activity.json()["items"]}
    assert {
        "marketplace.listing.create",
        "marketplace.listing.submit",
        "marketplace.listing.approve",
        "marketplace.listing.publish",
        "marketplace.listing.new_version",
    } <= actions


def test_rejection_requires_reason_and_author_can_revise_rejected_listing(
    client: TestClient, register, db_session
) -> None:
    author = register(email="market-reject-author@example.com")
    moderator = register(email="market-reject-mod@example.com")
    author_headers = _headers(author["access_token"], author["organization_id"])
    moderator_headers = _headers(
        moderator["access_token"], moderator["organization_id"]
    )
    _make_platform_admin(db_session, moderator["user_id"])

    listing = client.post(
        "/api/v1/marketplace/listings",
        headers=author_headers,
        json=_listing_payload(name="Factures fournisseurs"),
    ).json()
    client.post(
        f"/api/v1/marketplace/listings/{listing['id']}/submit",
        headers=author_headers,
    )

    blank_reason = client.post(
        f"/api/v1/marketplace/moderation/{listing['id']}/reject",
        headers=moderator_headers,
        json={"reason": "   "},
    )
    assert blank_reason.status_code == 422

    rejected = client.post(
        f"/api/v1/marketplace/moderation/{listing['id']}/reject",
        headers=moderator_headers,
        json={"reason": "Description trop vague"},
    )
    assert rejected.status_code == 200, rejected.text
    body = rejected.json()
    assert body["status"] == "rejected"
    assert body["rejection_reason"] == "Description trop vague"

    revised = client.patch(
        f"/api/v1/marketplace/listings/{listing['id']}",
        headers=author_headers,
        json={"description": "Vérifie les factures fournisseurs du mois."},
    )
    assert revised.status_code == 200, revised.text
    revised_body = revised.json()
    assert revised_body["status"] == "draft"
    assert revised_body["rejection_reason"] is None
    assert revised_body["reviewed_at"] is None

    resubmitted = client.post(
        f"/api/v1/marketplace/listings/{listing['id']}/submit",
        headers=author_headers,
    )
    assert resubmitted.status_code == 200
    assert resubmitted.json()["status"] == "pending"


def test_withdrawn_listing_leaves_catalog_and_cannot_be_installed(
    client: TestClient, register, db_session
) -> None:
    author = register(email="market-withdraw@example.com")
    moderator = register(email="market-withdraw-mod@example.com")
    author_headers = _headers(author["access_token"], author["organization_id"])
    moderator_headers = _headers(
        moderator["access_token"], moderator["organization_id"]
    )
    _make_platform_admin(db_session, moderator["user_id"])

    listing = client.post(
        "/api/v1/marketplace/listings",
        headers=author_headers,
        json=_listing_payload(name="Clôture annuelle"),
    ).json()
    client.post(
        f"/api/v1/marketplace/listings/{listing['id']}/submit",
        headers=author_headers,
    )
    client.post(
        f"/api/v1/marketplace/moderation/{listing['id']}/approve",
        headers=moderator_headers,
    )
    client.post(
        f"/api/v1/marketplace/listings/{listing['id']}/publish",
        headers=author_headers,
    )

    withdrawn = client.post(
        f"/api/v1/marketplace/listings/{listing['id']}/withdraw",
        headers=author_headers,
    )
    assert withdrawn.status_code == 200, withdrawn.text
    assert withdrawn.json()["status"] == "withdrawn"

    catalog = client.get(
        "/api/v1/marketplace?q=Clôture annuelle", headers=author_headers
    )
    assert catalog.status_code == 200
    assert catalog.json() == []

    install = client.post(
        f"/api/v1/marketplace/{listing['id']}/install", headers=author_headers
    )
    assert install.status_code == 404
