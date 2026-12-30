import uuid
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.ai.llm import LLMResult
from app.ai.pricing import credits_for_cost, llm_cost_eur
from app.core.config import settings
from app.core.errors import QuotaExceededError
from app.modules.assistant.models import AiUsageEvent
from app.modules.assistant.service import record_usage
from app.modules.billing import credits as credits_service
from app.modules.billing.models import (
    CreditPack,
    CreditTransaction,
    CreditWallet,
    Plan,
    PlanFeature,
)


def _headers(token: str, org_id: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "X-Organization-Id": org_id}


def _wallet(db_session, organization_id: str) -> CreditWallet:
    return db_session.execute(
        select(CreditWallet).where(
            CreditWallet.organization_id == uuid.UUID(organization_id)
        )
    ).scalar_one()


def _set_limit(db_session, plan_code: str, key: str, limit: int | None) -> None:
    feature = db_session.execute(
        select(PlanFeature)
        .join(Plan, PlanFeature.plan_id == Plan.id)
        .where(Plan.code == plan_code, PlanFeature.key == key)
    ).scalar_one()
    feature.limit_value = limit
    db_session.commit()


def test_cost_to_credit_conversion_and_model_pricing(monkeypatch) -> None:
    assert credits_for_cost(0.0) == 0
    assert credits_for_cost(-0.5) == 0
    assert credits_for_cost(0.001) == 1
    assert credits_for_cost(0.01) == 1
    assert credits_for_cost(0.011) == 2
    assert credits_for_cost(2.0) == 200

    monkeypatch.setattr(
        settings,
        "AI_MODEL_PRICES",
        {"acme:pro": {"prompt": 0.5, "completion": 1.5}},
    )
    assert llm_cost_eur("acme", "pro", 1000, 1000) == pytest.approx(2.0)
    assert llm_cost_eur("acme", "other", 1000, 1000) == pytest.approx(0.0)

    monkeypatch.setattr(settings, "AI_MODEL_PRICES", {})
    monkeypatch.setattr(settings, "AI_COST_PER_1K_PROMPT", 0.2)
    monkeypatch.setattr(settings, "AI_COST_PER_1K_COMPLETION", 0.8)
    assert llm_cost_eur("other", "model", 500, 500) == pytest.approx(0.5)


def test_usage_exposes_credit_buckets_and_quotas(client: TestClient, register) -> None:
    account = register(email="credits-shape@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    response = client.get("/api/v1/billing/usage", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    credits = body["credits"]
    assert credits["balance"] == 100
    assert credits["monthly_balance"] == 100
    assert credits["pack_balance"] == 0
    assert credits["period_start"]

    features = {item["key"]: item for item in body["features"]}
    assert features["workflow_runs"]["limit"] == 20
    assert features["storage_bytes"]["limit"] == 100 * 1024 * 1024


def test_monthly_rollover_resets_plan_allocation_and_keeps_packs(
    client: TestClient, register, db_session
) -> None:
    account = register(email="credits-rollover@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    wallet = _wallet(db_session, account["organization_id"])
    wallet.monthly_balance = 12
    wallet.pack_balance = 300
    wallet.balance = 312
    wallet.period_start = datetime(2025, 1, 15, tzinfo=UTC)
    db_session.commit()

    response = client.get("/api/v1/billing/usage", headers=headers)
    assert response.status_code == 200, response.text
    credits = response.json()["credits"]
    assert credits["monthly_balance"] == 100
    assert credits["pack_balance"] == 300
    assert credits["balance"] == 400
    assert credits["period_start"].startswith(
        datetime.now(UTC).strftime("%Y-%m")
    )


def test_public_pack_catalog_and_purchase(client: TestClient, register) -> None:
    packs = client.get("/api/v1/billing/credits/packs")
    assert packs.status_code == 200, packs.text
    catalog = packs.json()
    assert [pack["code"] for pack in catalog] == ["starter", "pro", "scale"]
    assert [pack["credits"] for pack in catalog] == [5000, 15000, 50000]

    account = register(email="credits-pack@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    purchase = client.post(
        "/api/v1/billing/credits/packs/starter/purchase", headers=headers
    )
    assert purchase.status_code == 200, purchase.text
    body = purchase.json()
    assert body["pack"]["code"] == "starter"
    assert body["credits_added"] == 5000
    assert body["monthly_balance"] == 100
    assert body["pack_balance"] == 5000
    assert body["balance"] == 5100
    assert body["payment_reference"]

    transactions = client.get(
        "/api/v1/billing/credits/transactions", headers=headers
    ).json()
    pack_tx = next(item for item in transactions if item["kind"] == "pack_purchase")
    assert pack_tx["amount"] == 5000


def test_pack_credit_is_idempotent_by_payment_reference(
    client: TestClient, register, db_session
) -> None:
    account = register(email="credits-pack-idem@example.com")
    organization_id = uuid.UUID(account["organization_id"])

    first = credits_service.credit_pack_purchase(
        db_session,
        organization_id=organization_id,
        pack_code="starter",
        payment_reference="pay_same_reference",
    )
    db_session.commit()
    second = credits_service.credit_pack_purchase(
        db_session,
        organization_id=organization_id,
        pack_code="starter",
        payment_reference="pay_same_reference",
    )
    db_session.commit()

    assert first is True
    assert second is False
    wallet = _wallet(db_session, account["organization_id"])
    assert wallet.pack_balance == 5000
    assert wallet.balance == 5100


def test_llm_reservation_settlement_and_release(
    client: TestClient, register, db_session, monkeypatch
) -> None:
    monkeypatch.setattr(
        settings,
        "AI_MODEL_PRICES",
        {"fake:model": {"prompt": 1.0, "completion": 2.0}},
    )
    account = register(email="credits-llm@example.com")
    organization_id = uuid.UUID(account["organization_id"])
    user_id = uuid.UUID(account["user_id"])

    reservation = credits_service.reserve_llm_credits(
        db_session,
        organization_id=organization_id,
        user_id=user_id,
        operation="assistant.chat",
        provider="fake",
        model="model",
        prompt_tokens_est=100,
        max_tokens=50,
    )
    db_session.commit()
    assert reservation is not None
    # Estimated cost: 100 prompt tokens at 1 EUR/1k + 50 max completion at 2 EUR/1k = 0.20 EUR
    assert reservation.reserved_credits == 20
    wallet = _wallet(db_session, account["organization_id"])
    assert wallet.balance == 80
    assert wallet.monthly_balance == 80

    result = LLMResult(
        text="ok",
        provider="fake",
        model="model",
        prompt_tokens=100,
        completion_tokens=10,
        latency_ms=5,
    )
    event = record_usage(
        db_session,
        organization_id=organization_id,
        user_id=user_id,
        operation="assistant.chat",
        result=result,
        reservation=reservation,
    )
    db_session.commit()
    # Actual cost: 0.10 + 0.02 = 0.12 EUR -> 12 credits, 8 refunded.
    assert event.credits_charged == 12
    assert event.category == "llm"
    db_session.refresh(wallet)
    assert wallet.balance == 88
    assert wallet.monthly_balance == 88

    blocked_reservation = credits_service.reserve_llm_credits(
        db_session,
        organization_id=organization_id,
        user_id=user_id,
        operation="assistant.chat",
        provider="fake",
        model="model",
        prompt_tokens_est=100,
        max_tokens=50,
    )
    db_session.commit()
    assert blocked_reservation is not None
    db_session.refresh(wallet)
    assert wallet.balance == 68

    credits_service.release_llm_reservation(db_session, blocked_reservation)
    db_session.commit()
    db_session.refresh(wallet)
    assert wallet.balance == 88


def test_llm_reservation_raises_when_credits_insufficient(
    client: TestClient, register, db_session, monkeypatch
) -> None:
    monkeypatch.setattr(
        settings,
        "AI_MODEL_PRICES",
        {"fake:model": {"prompt": 1.0, "completion": 2.0}},
    )
    account = register(email="credits-llm-empty@example.com")
    wallet = _wallet(db_session, account["organization_id"])
    wallet.monthly_balance = 0
    wallet.pack_balance = 0
    wallet.balance = 0
    db_session.commit()

    with pytest.raises(QuotaExceededError) as excinfo:
        credits_service.reserve_llm_credits(
            db_session,
            organization_id=uuid.UUID(account["organization_id"]),
            user_id=uuid.UUID(account["user_id"]),
            operation="assistant.chat",
            provider="fake",
            model="model",
            prompt_tokens_est=100,
            max_tokens=50,
        )
    assert excinfo.value.status_code == 400


def test_ocr_and_processing_cost_charging(client: TestClient, register, db_session) -> None:
    account = register(email="credits-metering@example.com")
    organization_id = uuid.UUID(account["organization_id"])
    user_id = uuid.UUID(account["user_id"])

    ocr_event, _ = credits_service.charge_usage(
        db_session,
        organization_id=organization_id,
        user_id=user_id,
        operation="documents.ocr",
        category="ocr",
        provider="local",
        model="tesseract",
        quantity=4,
        unit="pages",
        cost_eur=0.02,
    )
    db_session.commit()
    assert ocr_event.credits_charged == 2
    assert ocr_event.category == "ocr"
    assert ocr_event.quantity == 4
    assert ocr_event.unit == "pages"
    wallet = _wallet(db_session, account["organization_id"])
    assert wallet.monthly_balance == 98

    free_event, _ = credits_service.charge_usage(
        db_session,
        organization_id=organization_id,
        user_id=user_id,
        operation="documents.ocr",
        category="ocr",
        provider="local",
        model="extractive",
        quantity=2,
        unit="pages",
        cost_eur=0.0,
    )
    db_session.commit()
    assert free_event.credits_charged == 0
    db_session.refresh(wallet)
    assert wallet.balance == 98


def test_document_upload_charges_processing_credit_and_tracks_storage(
    client: TestClient, register
) -> None:
    account = register(email="credits-doc@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    content = b"a,b\n1,2\n"

    response = client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": ("sample.csv", content, "text/csv")},
        data={"title": "Sample"},
    )
    assert response.status_code == 201, response.text

    usage = client.get("/api/v1/billing/usage", headers=headers).json()
    credits = usage["credits"]
    assert credits["balance"] == 99
    assert credits["monthly_balance"] == 99
    features = {item["key"]: item for item in usage["features"]}
    assert features["storage_bytes"]["used"] == len(content)

    transactions = client.get(
        "/api/v1/billing/credits/transactions", headers=headers
    ).json()
    assert any(
        item["kind"] == "processing_charge" and item["amount"] == -1
        for item in transactions
    )


def test_quota_blocks_document_upload_when_limit_reached(
    client: TestClient, register, db_session
) -> None:
    account = register(email="quota-docs@example.com")
    _set_limit(db_session, "free", "documents", 0)
    headers = _headers(account["access_token"], account["organization_id"])

    response = client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": ("sample.csv", b"a,b\n1,2\n", "text/csv")},
    )
    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "quota_exceeded"


def test_quota_blocks_upload_when_storage_exceeded(
    client: TestClient, register, db_session
) -> None:
    account = register(email="quota-storage@example.com")
    _set_limit(db_session, "free", "storage_bytes", 5)
    headers = _headers(account["access_token"], account["organization_id"])

    response = client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": ("sample.csv", b"a,b\n1,2\n", "text/csv")},
    )
    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "quota_exceeded"


def test_quota_blocks_members_dashboards_and_reports(
    client: TestClient, register, db_session
) -> None:
    owner = register(email="quota-owner@example.com")
    register(email="quota-invitee@example.com")
    owner_headers = _headers(owner["access_token"], owner["organization_id"])

    _set_limit(db_session, "free", "members", 0)
    member = client.post(
        "/api/v1/organizations/current/members",
        headers=owner_headers,
        json={"email": "quota-invitee@example.com", "role": "reader"},
    )
    assert member.status_code == 400, member.text
    assert member.json()["error"]["code"] == "quota_exceeded"

    _set_limit(db_session, "free", "dashboards", 0)
    dashboard = client.post(
        "/api/v1/dashboards", headers=owner_headers, json={"title": "Bloqué"}
    )
    assert dashboard.status_code == 400, dashboard.text
    assert dashboard.json()["error"]["code"] == "quota_exceeded"

    _set_limit(db_session, "free", "reports", 0)
    report = client.post(
        "/api/v1/reports",
        headers=owner_headers,
        json={
            "title": "Rapport bloqué",
            "frequency": "weekly",
            "schedule_enabled": False,
        },
    )
    assert report.status_code == 400, report.text
    assert report.json()["error"]["code"] == "quota_exceeded"


def test_quota_blocks_workflow_run_when_monthly_limit_reached(
    client: TestClient, register, db_session
) -> None:
    account = register(email="quota-workflow@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    created = client.post(
        "/api/v1/workflows",
        headers=headers,
        json={
            "name": "Quota workflow",
            "steps": [{"type": "noop", "config": {}}],
        },
    )
    assert created.status_code == 201, created.text
    workflow_id = created.json()["id"]
    published = client.post(f"/api/v1/workflows/{workflow_id}/publish", headers=headers)
    assert published.status_code == 200, published.text

    _set_limit(db_session, "free", "workflow_runs", 0)
    run = client.post(
        f"/api/v1/workflows/{workflow_id}/run",
        headers=headers,
        json={"idempotency_key": "quota-run-1"},
    )
    assert run.status_code == 400, run.text
    assert run.json()["error"]["code"] == "quota_exceeded"


def test_pack_catalog_seeded_without_duplicates(client: TestClient) -> None:
    from app.modules.billing import service as billing_service

    client.get("/api/v1/billing/credits/packs")
    client.get("/api/v1/billing/credits/packs")
    packs = client.get("/api/v1/billing/credits/packs").json()
    assert len(packs) == 3
    assert isinstance(packs[0], dict)
    assert CreditPack.__tablename__ == "credit_packs"
    assert billing_service is not None
    assert AiUsageEvent is not None
    assert CreditTransaction is not None


def test_downgrade_blocks_writes_but_preserves_reads(
    client: TestClient, register, db_session
) -> None:
    account = register(email="quota-downgrade@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    uploaded = client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": ("keep.csv", b"a,b\n1,2\n", "text/csv")},
    )
    assert uploaded.status_code == 201, uploaded.text
    document_id = uploaded.json()["id"]
    usage_before = client.get("/api/v1/billing/usage", headers=headers).json()
    assert usage_before["over_quota"] is False
    assert usage_before["over_quota_features"] == []

    _set_limit(db_session, "free", "documents", 0)
    _set_limit(db_session, "free", "storage_bytes", 1)

    usage = client.get("/api/v1/billing/usage", headers=headers).json()
    assert usage["over_quota"] is True
    assert "documents" in usage["over_quota_features"]
    assert "storage_bytes" in usage["over_quota_features"]

    blocked = client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": ("blocked.csv", b"a,b\n3,4\n", "text/csv")},
    )
    assert blocked.status_code == 400, blocked.text
    assert blocked.json()["error"]["code"] == "quota_exceeded"
    assert blocked.json()["error"]["details"]["over_quota"] is True

    still_readable = client.get(
        f"/api/v1/documents/{document_id}", headers=headers
    )
    assert still_readable.status_code == 200, still_readable.text
    downloaded = client.get(
        f"/api/v1/documents/{document_id}/download", headers=headers
    )
    assert downloaded.status_code == 200, downloaded.text
    assert downloaded.content == b"a,b\n1,2\n"
    listed = client.get("/api/v1/documents", headers=headers)
    assert listed.status_code == 200, listed.text
    assert any(item["id"] == document_id for item in listed.json()["items"])


def test_llm_reservation_clamps_max_tokens_to_hard_cap(
    client: TestClient, register, db_session, monkeypatch
) -> None:
    monkeypatch.setattr(
        settings,
        "AI_MODEL_PRICES",
        {"fake:model": {"prompt": 0.0, "completion": 1.0}},
    )
    monkeypatch.setattr(settings, "LLM_HARD_MAX_TOKENS", 10)
    account = register(email="credits-hard-cap@example.com")

    reservation = credits_service.reserve_llm_credits(
        db_session,
        organization_id=uuid.UUID(account["organization_id"]),
        user_id=uuid.UUID(account["user_id"]),
        operation="assistant.chat",
        provider="fake",
        model="model",
        prompt_tokens_est=0,
        max_tokens=1000,
    )

    assert reservation.cost_eur == pytest.approx(0.01)
    assert reservation.reserved_credits == 1


def test_document_processing_reserves_worst_case_ocr_credits_before_extract(
    client: TestClient, register, db_session, monkeypatch
) -> None:
    import fitz

    account = register(email="credits-ocr-reserve@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    wallet = _wallet(db_session, account["organization_id"])
    wallet.monthly_balance = 1
    wallet.pack_balance = 0
    wallet.balance = 1
    db_session.commit()

    pdf = fitz.open()
    for _ in range(2):
        pdf.new_page()
    pdf_bytes = pdf.tobytes()
    pdf.close()

    from app.modules.documents import service as documents_service

    called = {"value": False}

    def fail_extract(*args, **kwargs):
        called["value"] = True
        raise AssertionError("extract_blocks must not run without reserved credits")

    monkeypatch.setattr(documents_service, "extract_blocks", fail_extract)

    response = client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": ("scan.pdf", pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "failed"
    assert called["value"] is False
    db_session.refresh(wallet)
    assert wallet.balance == 1
