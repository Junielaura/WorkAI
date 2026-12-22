from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

CSV_CONTENT = (
    b"Date;Region;Montant;Quantite\n"
    b"2026-01-05;Nord;1000;10\n"
    b"2026-02-10;Sud;1500;15\n"
    b"2026-03-15;Nord;500;5\n"
    b"2026-04-20;Sud;;10\n"
)


def _headers(token: str, org_id: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "X-Organization-Id": org_id,
    }


def _upload(
    client: TestClient,
    headers: dict[str, str],
    *,
    filename: str = "ventes.csv",
    content: bytes = CSV_CONTENT,
    content_type: str = "text/csv",
    title: str = "Ventes 2026",
) -> str:
    response = client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": (filename, content, content_type)},
        data={"title": title},
    )
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "ready"
    return response.json()["id"]


def _create_dashboard(
    client: TestClient, headers: dict[str, str], title: str = "Ventes"
) -> dict:
    response = client.post(
        "/api/v1/dashboards",
        headers=headers,
        json={"title": title, "description": "Suivi commercial"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _add_dataset(
    client: TestClient,
    headers: dict[str, str],
    dashboard_id: str,
    document_id: str,
) -> dict:
    response = client.post(
        f"/api/v1/dashboards/{dashboard_id}/datasets",
        headers=headers,
        json={"document_id": document_id},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _add_kpi(
    client: TestClient,
    headers: dict[str, str],
    dashboard_id: str,
    dataset_id: str,
    *,
    name: str = "Montant total",
    spec: dict | None = None,
):
    return client.post(
        f"/api/v1/dashboards/{dashboard_id}/kpis",
        headers=headers,
        json={
            "dataset_id": dataset_id,
            "name": name,
            "definition": "Somme des montants",
            "unit": "EUR",
            "spec": spec or {"aggregation": "sum", "column": "Montant"},
        },
    )


def _create_report(
    client: TestClient,
    headers: dict[str, str],
    *,
    document_ids: list[str] | None = None,
    dashboard_id: str | None = None,
    title: str = "Rapport mensuel",
    frequency: str = "monthly",
    timezone: str = "Europe/Paris",
    compare_previous: bool = True,
    schedule_enabled: bool = True,
):
    payload: dict = {
        "title": title,
        "frequency": frequency,
        "timezone": timezone,
        "document_ids": document_ids or [],
        "compare_previous": compare_previous,
        "schedule_enabled": schedule_enabled,
    }
    if dashboard_id is not None:
        payload["dashboard_id"] = dashboard_id
    return client.post("/api/v1/reports", headers=headers, json=payload)


def _run(
    client: TestClient,
    headers: dict[str, str],
    report_id: str,
    *,
    period_start: str | None = None,
    period_end: str | None = None,
):
    payload: dict = {}
    if period_start is not None:
        payload["period_start"] = period_start
    if period_end is not None:
        payload["period_end"] = period_end
    return client.post(
        f"/api/v1/reports/{report_id}/run", headers=headers, json=payload
    )


def _add_member(
    client: TestClient, owner_headers: dict[str, str], email: str, role: str
) -> dict:
    response = client.post(
        "/api/v1/organizations/current/members",
        headers=owner_headers,
        json={"email": email, "role": role},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _account_with_document(
    client: TestClient, register, email: str = "report-owner@example.com"
) -> tuple[dict[str, str], str]:
    account = register(email=email)
    headers = _headers(account["access_token"], account["organization_id"])
    return headers, _upload(client, headers)


def test_create_report_and_schedule(client: TestClient, register) -> None:
    headers, document_id = _account_with_document(client, register)

    response = _create_report(client, headers, document_ids=[document_id])
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "draft"
    assert body["frequency"] == "monthly"
    assert body["timezone"] == "Europe/Paris"
    assert body["document_ids"] == [document_id]
    assert body["dashboard_id"] is None
    assert body["compare_previous"] is True
    assert body["schedule_enabled"] is True
    assert body["next_run_at"] is not None
    assert body["last_run_at"] is None
    assert body["latest_run"] is None

    listing = client.get("/api/v1/reports", headers=headers)
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    detail = client.get(f"/api/v1/reports/{body['id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["runs"] == []

    patched = client.patch(
        f"/api/v1/reports/{body['id']}",
        headers=headers,
        json={"title": "Rapport hebdomadaire", "frequency": "weekly", "schedule_enabled": False},
    )
    assert patched.status_code == 200, patched.text
    updated = patched.json()
    assert updated["title"] == "Rapport hebdomadaire"
    assert updated["frequency"] == "weekly"
    assert updated["schedule_enabled"] is False
    assert updated["next_run_at"] is None

    resumed = client.patch(
        f"/api/v1/reports/{body['id']}",
        headers=headers,
        json={"schedule_enabled": True},
    )
    assert resumed.status_code == 200
    assert resumed.json()["next_run_at"] is not None


def test_manual_run_generates_deterministic_report(client: TestClient, register) -> None:
    headers, document_id = _account_with_document(client, register)
    report = _create_report(
        client, headers, document_ids=[document_id], title="Rapport ventes"
    ).json()

    first = _run(
        client,
        headers,
        report["id"],
        period_start="2026-02-01",
        period_end="2026-02-28",
    )
    assert first.status_code == 201, first.text
    run = first.json()
    assert run["status"] == "review"
    assert run["period_start"] == "2026-02-01"
    assert run["period_end"] == "2026-02-28"
    assert run["generated_at"] is not None
    assert run["generator"] == "deterministic-report-v1"
    assert run["checks"]["complete"] is True
    assert run["checks"]["fresh"] is True
    assert run["checks"]["warnings"] == []

    content = run["content"]
    assert content["report"]["title"] == "Rapport ventes"
    assert content["report"]["period_start"] == "2026-02-01"
    assert len(content["sources"]) == 1
    source = content["sources"][0]
    assert source["document_id"] == document_id
    assert source["version_number"] == 1
    assert source["status"] == "ready"
    assert source["fresh"] is True
    assert source["age_days"] is not None
    assert any("1/1" in highlight for highlight in content["highlights"])
    assert any("Rapport ventes" in highlight for highlight in content["highlights"])

    report_after = client.get(f"/api/v1/reports/{report['id']}", headers=headers).json()
    assert report_after["status"] == "review"
    assert report_after["last_run_at"] is not None
    assert report_after["latest_run"]["id"] == run["id"]
    assert len(report_after["runs"]) == 1

    duplicate = _run(
        client,
        headers,
        report["id"],
        period_start="2026-02-01",
        period_end="2026-02-28",
    )
    assert duplicate.status_code == 200, duplicate.text
    assert duplicate.json()["id"] == run["id"]

    runs = client.get(f"/api/v1/reports/{report['id']}/runs", headers=headers)
    assert runs.status_code == 200
    assert len(runs.json()) == 1


def test_run_without_usable_sources_fails_and_notifies(
    client: TestClient, register
) -> None:
    headers, document_id = _account_with_document(client, register)
    empty = _create_report(client, headers)
    assert empty.status_code == 422

    report = _create_report(client, headers, document_ids=[document_id]).json()
    deleted = client.delete(f"/api/v1/documents/{document_id}", headers=headers)
    assert deleted.status_code == 204

    run = _run(
        client,
        headers,
        report["id"],
        period_start="2026-02-01",
        period_end="2026-02-28",
    )
    assert run.status_code == 201, run.text
    body = run.json()
    assert body["status"] == "failed"
    assert body["error_message"]
    assert body["checks"]["complete"] is False
    assert body["content"] == {}

    detail = client.get(f"/api/v1/reports/{report['id']}", headers=headers).json()
    assert detail["status"] == "failed"
    assert detail["latest_run"]["status"] == "failed"

    notifications = client.get("/api/v1/notifications", headers=headers)
    assert notifications.status_code == 200
    items = notifications.json()
    assert any(item["kind"] == "report.failed" for item in items)
    assert any(item["resource_id"] == body["id"] for item in items)


def test_dashboard_kpis_and_previous_period_comparison(
    client: TestClient, register
) -> None:
    headers, document_id = _account_with_document(client, register)
    dashboard = _create_dashboard(client, headers)
    dataset = _add_dataset(client, headers, dashboard["id"], document_id)
    kpi = _add_kpi(client, headers, dashboard["id"], dataset["id"])
    assert kpi.status_code == 201, kpi.text

    report = _create_report(
        client,
        headers,
        dashboard_id=dashboard["id"],
        title="Rapport dashboard",
    ).json()

    first = _run(
        client,
        headers,
        report["id"],
        period_start="2026-02-01",
        period_end="2026-02-28",
    )
    assert first.status_code == 201, first.text
    first_body = first.json()
    assert first_body["checks"]["complete"] is True
    assert first_body["content"]["dashboard"]["id"] == dashboard["id"]
    assert len(first_body["content"]["sources"]) == 0
    assert len(first_body["content"]["kpis"]) == 1
    first_kpi = first_body["content"]["kpis"][0]
    assert first_kpi["name"] == "Montant total"
    assert first_kpi["value"] == 3000.0
    assert first_kpi["previous_report_value"] is None
    assert first_kpi["report_delta"] is None

    second = _run(
        client,
        headers,
        report["id"],
        period_start="2026-03-01",
        period_end="2026-03-31",
    )
    assert second.status_code == 201, second.text
    second_body = second.json()
    assert len(second_body["content"]["kpis"]) == 1
    second_kpi = second_body["content"]["kpis"][0]
    assert second_kpi["previous_report_value"] == 3000.0
    assert second_kpi["report_delta"] == 0.0
    assert any("Montant total" in item for item in second_body["content"]["highlights"])

    immutable = client.get(
        f"/api/v1/reports/{report['id']}/runs/{first_body['id']}", headers=headers
    )
    assert immutable.status_code == 200
    assert immutable.json()["content"]["kpis"][0]["previous_report_value"] is None


def test_report_validation_lifecycle(client: TestClient, register) -> None:
    owner = register(email="report-lifecycle@example.com", organization_name="Cycle")
    validator = register(
        email="report-lifecycle-validator@example.com", organization_name="Home"
    )
    owner_headers = _headers(owner["access_token"], owner["organization_id"])
    _add_member(
        client, owner_headers, "report-lifecycle-validator@example.com", "validator"
    )
    validator_headers = _headers(validator["access_token"], owner["organization_id"])

    document_id = _upload(client, owner_headers)
    report = _create_report(client, owner_headers, document_ids=[document_id]).json()
    run = _run(
        client,
        owner_headers,
        report["id"],
        period_start="2026-02-01",
        period_end="2026-02-28",
    )
    assert run.status_code == 201
    run_id = run.json()["id"]

    blocked_publish = client.post(
        f"/api/v1/reports/{report['id']}/runs/{run_id}/publish",
        headers=validator_headers,
    )
    assert blocked_publish.status_code == 400

    approved = client.post(
        f"/api/v1/reports/{report['id']}/runs/{run_id}/approve",
        headers=validator_headers,
        json={"comment": "Contrôles conformes"},
    )
    assert approved.status_code == 200, approved.text
    approved_body = approved.json()
    assert approved_body["status"] == "approved"
    assert approved_body["approved_at"] is not None
    assert approved_body["comment"] == "Contrôles conformes"
    assert approved_body["approved_by"] == validator["user_id"]

    published = client.post(
        f"/api/v1/reports/{report['id']}/runs/{run_id}/publish",
        headers=validator_headers,
    )
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "published"
    assert published.json()["published_at"] is not None

    archived = client.post(
        f"/api/v1/reports/{report['id']}/runs/{run_id}/archive",
        headers=validator_headers,
    )
    assert archived.status_code == 200, archived.text
    assert archived.json()["status"] == "archived"
    assert archived.json()["archived_at"] is not None
    assert (
        client.post(
            f"/api/v1/reports/{report['id']}/runs/{run_id}/archive",
            headers=validator_headers,
        ).status_code
        == 400
    )

    rejected_report = _create_report(
        client, owner_headers, document_ids=[document_id], title="Rapport rejeté"
    ).json()
    rejected_run = _run(
        client,
        owner_headers,
        rejected_report["id"],
        period_start="2026-02-01",
        period_end="2026-02-28",
    ).json()
    rejected = client.post(
        f"/api/v1/reports/{rejected_report['id']}/runs/{rejected_run['id']}/reject",
        headers=validator_headers,
        json={"comment": "Sources insuffisantes"},
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "rejected"
    assert rejected.json()["rejected_at"] is not None
    assert rejected.json()["comment"] == "Sources insuffisantes"
    assert (
        client.post(
            f"/api/v1/reports/{rejected_report['id']}/runs/{rejected_run['id']}/publish",
            headers=validator_headers,
        ).status_code
        == 400
    )


def test_report_rbac_and_tenant_isolation(client: TestClient, register) -> None:
    owner = register(email="report-owner-rbac@example.com", organization_name="Rbac")
    collaborator = register(
        email="report-collab@example.com", organization_name="Collab Home"
    )
    validator = register(
        email="report-validator@example.com", organization_name="Validator Home"
    )
    reader = register(email="report-reader@example.com", organization_name="Reader Home")
    stranger = register(
        email="report-stranger@example.com", organization_name="Other Org"
    )
    owner_headers = _headers(owner["access_token"], owner["organization_id"])
    _add_member(client, owner_headers, "report-collab@example.com", "collaborator")
    _add_member(client, owner_headers, "report-validator@example.com", "validator")
    _add_member(client, owner_headers, "report-reader@example.com", "reader")
    collaborator_headers = _headers(
        collaborator["access_token"], owner["organization_id"]
    )
    validator_headers = _headers(validator["access_token"], owner["organization_id"])
    reader_headers = _headers(reader["access_token"], owner["organization_id"])
    stranger_headers = _headers(stranger["access_token"], stranger["organization_id"])

    document_id = _upload(client, owner_headers)
    report = _create_report(client, owner_headers, document_ids=[document_id]).json()
    run = _run(
        client,
        owner_headers,
        report["id"],
        period_start="2026-02-01",
        period_end="2026-02-28",
    ).json()

    assert (
        client.get(f"/api/v1/reports/{report['id']}", headers=reader_headers).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/reports",
            headers=reader_headers,
            json={"title": "Interdit", "document_ids": [document_id]},
        ).status_code
        == 403
    )

    created = _create_report(
        client, collaborator_headers, document_ids=[document_id], title="Collab"
    )
    assert created.status_code == 201, created.text
    collaborator_run = _run(
        client,
        collaborator_headers,
        created.json()["id"],
        period_start="2026-02-01",
        period_end="2026-02-28",
    )
    assert collaborator_run.status_code == 201, collaborator_run.text

    assert (
        client.post(
            f"/api/v1/reports/{report['id']}/runs/{run['id']}/approve",
            headers=collaborator_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/reports",
            headers=validator_headers,
            json={"title": "Interdit", "document_ids": [document_id]},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/reports/{report['id']}/runs/{run['id']}/approve",
            headers=validator_headers,
        ).status_code
        == 200
    )

    assert (
        client.get(
            f"/api/v1/reports/{report['id']}", headers=stranger_headers
        ).status_code
        == 404
    )


def test_report_exports(client: TestClient, register) -> None:
    headers, document_id = _account_with_document(client, register)
    report = _create_report(
        client, headers, document_ids=[document_id], title="Export ventes"
    ).json()
    run = _run(
        client,
        headers,
        report["id"],
        period_start="2026-02-01",
        period_end="2026-02-28",
    ).json()

    payload = client.get(
        f"/api/v1/reports/{report['id']}/runs/{run['id']}/export?format=json",
        headers=headers,
    )
    assert payload.status_code == 200
    body = payload.json()
    assert body["generator"] == "deterministic-report-v1"
    assert body["content"]["report"]["title"] == "Export ventes"

    latest = client.get(
        f"/api/v1/reports/{report['id']}/export?format=json", headers=headers
    )
    assert latest.status_code == 200
    assert latest.json()["content"]["report"]["title"] == "Export ventes"

    csv_export = client.get(
        f"/api/v1/reports/{report['id']}/runs/{run['id']}/export?format=csv",
        headers=headers,
    )
    assert csv_export.status_code == 200
    assert csv_export.headers["content-type"].startswith("text/csv")
    text = csv_export.content.decode("utf-8-sig")
    assert "Export ventes" in text
    assert "2026-02-01" in text
    assert "Ventes 2026" in text

    docx_export = client.get(
        f"/api/v1/reports/{report['id']}/runs/{run['id']}/export?format=docx",
        headers=headers,
    )
    assert docx_export.status_code == 200
    assert docx_export.content[:2] == b"PK"

    pdf_export = client.get(
        f"/api/v1/reports/{report['id']}/runs/{run['id']}/export?format=pdf",
        headers=headers,
    )
    assert pdf_export.status_code == 200
    assert pdf_export.content[:4] == b"%PDF"

    xlsx_export = client.get(
        f"/api/v1/reports/{report['id']}/runs/{run['id']}/export?format=xlsx",
        headers=headers,
    )
    assert xlsx_export.status_code == 200
    assert xlsx_export.content[:2] == b"PK"


def test_update_and_delete_report_cascades_runs(client: TestClient, register) -> None:
    headers, document_id = _account_with_document(client, register)
    report = _create_report(client, headers, document_ids=[document_id]).json()
    run = _run(
        client,
        headers,
        report["id"],
        period_start="2026-02-01",
        period_end="2026-02-28",
    ).json()

    cleared = client.patch(
        f"/api/v1/reports/{report['id']}",
        headers=headers,
        json={"document_ids": []},
    )
    assert cleared.status_code == 400

    deleted = client.delete(f"/api/v1/reports/{report['id']}", headers=headers)
    assert deleted.status_code == 204
    assert (
        client.get(f"/api/v1/reports/{report['id']}", headers=headers).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/reports/{report['id']}/runs/{run['id']}", headers=headers
        ).status_code
        == 404
    )


def test_period_and_next_run_computation() -> None:
    from app.modules.reports.service import next_run_at, resolve_period

    now = datetime(2026, 2, 10, 12, tzinfo=UTC)
    local = ZoneInfo("Europe/Paris")
    assert now.astimezone(local).date().isoformat() == "2026-02-10"

    daily_start, daily_end = resolve_period("daily", "Europe/Paris", now=now)
    assert daily_start == daily_end
    assert daily_start.isoformat() == "2026-02-09"
    daily_next = next_run_at("daily", "Europe/Paris", now=now).astimezone(local)
    assert daily_next.date().isoformat() == "2026-02-11"
    assert daily_next.hour == 0

    weekly_start, weekly_end = resolve_period("weekly", "Europe/Paris", now=now)
    assert weekly_start.isoformat() == "2026-02-02"
    assert weekly_end.isoformat() == "2026-02-08"
    weekly_next = next_run_at("weekly", "Europe/Paris", now=now).astimezone(local)
    assert weekly_next.date().isoformat() == "2026-02-16"
    assert weekly_next.hour == 0

    monthly_start, monthly_end = resolve_period("monthly", "Europe/Paris", now=now)
    assert monthly_start.isoformat() == "2026-01-01"
    assert monthly_end.isoformat() == "2026-01-31"
    monthly_next = next_run_at("monthly", "Europe/Paris", now=now).astimezone(local)
    assert monthly_next.date().isoformat() == "2026-03-01"
    assert monthly_next.hour == 0


def test_report_validation_errors(client: TestClient, register) -> None:
    headers, document_id = _account_with_document(client, register)

    bad_timezone = _create_report(
        client, headers, document_ids=[document_id], timezone="Mars/Olympus"
    )
    assert bad_timezone.status_code == 422

    bad_frequency = _create_report(
        client, headers, document_ids=[document_id], frequency="hourly"
    )
    assert bad_frequency.status_code == 422

    report = _create_report(client, headers, document_ids=[document_id]).json()
    inverted = _run(
        client,
        headers,
        report["id"],
        period_start="2026-03-01",
        period_end="2026-02-01",
    )
    assert inverted.status_code == 400

    partial = _run(client, headers, report["id"], period_start="2026-02-01")
    assert partial.status_code == 422


def test_notifications_are_listed_and_read(client: TestClient, register) -> None:
    headers, document_id = _account_with_document(client, register)
    report = _create_report(client, headers, document_ids=[document_id]).json()
    run = _run(
        client,
        headers,
        report["id"],
        period_start="2026-02-01",
        period_end="2026-02-28",
    ).json()

    listing = client.get("/api/v1/notifications", headers=headers)
    assert listing.status_code == 200
    items = listing.json()
    assert len(items) == 1
    assert items[0]["kind"] == "report.ready"
    assert items[0]["resource_id"] == run["id"]
    assert items[0]["read_at"] is None

    marked = client.post(
        f"/api/v1/notifications/{items[0]['id']}/read", headers=headers
    )
    assert marked.status_code == 200
    assert marked.json()["read_at"] is not None

    unread = client.get(
        "/api/v1/notifications?unread_only=true", headers=headers
    )
    assert unread.status_code == 200
    assert unread.json() == []
