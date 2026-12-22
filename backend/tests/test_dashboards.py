import io

import fitz
from fastapi.testclient import TestClient
from openpyxl import Workbook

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


def _pdf_bytes(text: str) -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    data = document.tobytes()
    document.close()
    return data


def _xlsx_bytes(sheets: dict[str, list[list[object]]]) -> bytes:
    workbook = Workbook()
    default = workbook.active
    workbook.remove(default)
    for name, rows in sheets.items():
        sheet = workbook.create_sheet(title=name)
        for row in rows:
            sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _upload(
    client: TestClient,
    headers: dict[str, str],
    *,
    filename: str,
    content: bytes,
    content_type: str,
    title: str | None = None,
) -> str:
    response = client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": (filename, content, content_type)},
        data={"title": title} if title else {},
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
    sheet_name: str | None = None,
) -> dict:
    response = client.post(
        f"/api/v1/dashboards/{dashboard_id}/datasets",
        headers=headers,
        json={"document_id": document_id, "sheet_name": sheet_name},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _add_kpi(
    client: TestClient,
    headers: dict[str, str],
    dashboard_id: str,
    dataset_id: str,
    *,
    name: str,
    spec: dict,
    definition: str = "Indicateur de test",
    unit: str = "EUR",
    period_label: str | None = None,
):
    payload: dict = {
        "dataset_id": dataset_id,
        "name": name,
        "definition": definition,
        "unit": unit,
        "spec": spec,
    }
    if period_label is not None:
        payload["period_label"] = period_label
    return client.post(
        f"/api/v1/dashboards/{dashboard_id}/kpis", headers=headers, json=payload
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


def _csv_account(client: TestClient, register) -> tuple[dict[str, str], dict[str, str]]:
    account = register(email="dash-csv@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    document_id = _upload(
        client,
        headers,
        filename="ventes.csv",
        content=CSV_CONTENT,
        content_type="text/csv",
        title="Ventes 2026",
    )
    return headers, {"document_id": document_id, **account}


def test_dataset_profiles_columns_and_missing_values(
    client: TestClient, register
) -> None:
    headers, data = _csv_account(client, register)
    dashboard = _create_dashboard(client, headers)

    dataset = _add_dataset(client, headers, dashboard["id"], data["document_id"])
    assert dataset["document_title"] == "Ventes 2026"
    assert dataset["extension"] == ".csv"
    assert dataset["row_count"] == 4
    assert dataset["column_count"] == 4
    assert dataset["missing_total"] == 1
    assert dataset["status"] == "fresh"
    assert len(dataset["preview_rows"]) == 4

    columns = {column["key"]: column for column in dataset["columns"]}
    assert columns["Date"]["kind"] == "date"
    assert columns["Region"]["kind"] == "text"
    assert columns["Montant"]["kind"] == "numeric"
    assert columns["Montant"]["missing"] == 1
    assert columns["Region"]["missing"] == 0

    detail = client.get(f"/api/v1/dashboards/{dashboard['id']}", headers=headers)
    assert detail.status_code == 200
    body = detail.json()
    assert len(body["datasets"]) == 1
    assert body["dataset_count"] == 1
    assert body["kpi_count"] == 0


def test_kpi_deterministic_aggregations_and_metadata(
    client: TestClient, register
) -> None:
    headers, data = _csv_account(client, register)
    dashboard = _create_dashboard(client, headers)
    dataset = _add_dataset(client, headers, dashboard["id"], data["document_id"])

    total = _add_kpi(
        client,
        headers,
        dashboard["id"],
        dataset["id"],
        name="Montant total",
        definition="Somme des montants de la période",
        unit="EUR",
        period_label="Exercice 2026",
        spec={"aggregation": "sum", "column": "Montant"},
    )
    assert total.status_code == 201, total.text
    body = total.json()
    assert body["value"] == 3000.0
    assert body["unit"] == "EUR"
    assert body["period"] == "Exercice 2026"
    assert body["status"] == "fresh"
    assert body["computed_at"] is not None
    assert body["source_document_id"] == data["document_id"]
    assert body["source_document_title"] == "Ventes 2026"
    assert "SUM(Montant)" in body["formula"]

    counted = _add_kpi(
        client,
        headers,
        dashboard["id"],
        dataset["id"],
        name="Montants renseignés",
        spec={"aggregation": "count", "column": "Montant"},
    )
    assert counted.status_code == 201, counted.text
    assert counted.json()["value"] == 3.0

    nord = _add_kpi(
        client,
        headers,
        dashboard["id"],
        dataset["id"],
        name="Montant Nord",
        spec={
            "aggregation": "avg",
            "column": "Montant",
            "filters": [
                {"column": "Region", "operator": "eq", "value": "Nord"},
            ],
        },
    )
    assert nord.status_code == 201, nord.text
    assert nord.json()["value"] == 750.0
    assert "Region = Nord" in nord.json()["formula"]

    grouped = _add_kpi(
        client,
        headers,
        dashboard["id"],
        dataset["id"],
        name="Montant par région",
        spec={"aggregation": "sum", "column": "Montant", "group_by": "Region"},
    )
    assert grouped.status_code == 201, grouped.text
    series = grouped.json()["series"]
    assert {item["label"] for item in series} == {"Nord", "Sud"}
    assert all(item["value"] == 1500.0 for item in series)

    detail = client.get(f"/api/v1/dashboards/{dashboard['id']}", headers=headers).json()
    assert detail["kpi_count"] == 4
    assert len(detail["kpis"]) == 4


def test_kpi_temporal_period_and_comparison(client: TestClient, register) -> None:
    headers, data = _csv_account(client, register)
    dashboard = _create_dashboard(client, headers)
    dataset = _add_dataset(client, headers, dashboard["id"], data["document_id"])

    monthly = _add_kpi(
        client,
        headers,
        dashboard["id"],
        dataset["id"],
        name="Montant février",
        spec={
            "aggregation": "sum",
            "column": "Montant",
            "period": {
                "column": "Date",
                "granularity": "month",
                "value": "2026-02",
                "compare_previous": True,
            },
        },
    )
    assert monthly.status_code == 201, monthly.text
    body = monthly.json()
    assert body["value"] == 1500.0
    assert body["previous_value"] == 1000.0
    assert body["delta"] == 500.0
    assert body["delta_pct"] == 50.0
    assert "2026-02" in body["period"]

    filtered = _add_kpi(
        client,
        headers,
        dashboard["id"],
        dataset["id"],
        name="Montants supérieurs à 1000",
        spec={
            "aggregation": "sum",
            "column": "Montant",
            "filters": [
                {"column": "Montant", "operator": "gte", "value": 1000},
            ],
        },
    )
    assert filtered.status_code == 201, filtered.text
    assert filtered.json()["value"] == 2500.0


def test_kpi_rejects_unknown_or_non_numeric_columns(
    client: TestClient, register
) -> None:
    headers, data = _csv_account(client, register)
    dashboard = _create_dashboard(client, headers)
    dataset = _add_dataset(client, headers, dashboard["id"], data["document_id"])

    unknown = _add_kpi(
        client,
        headers,
        dashboard["id"],
        dataset["id"],
        name="Inconnu",
        spec={"aggregation": "sum", "column": "Absente"},
    )
    assert unknown.status_code == 400
    assert unknown.json()["error"]["code"] == "app_error"

    text_sum = _add_kpi(
        client,
        headers,
        dashboard["id"],
        dataset["id"],
        name="Somme région",
        spec={"aggregation": "sum", "column": "Region"},
    )
    assert text_sum.status_code == 400

    bad_period = _add_kpi(
        client,
        headers,
        dashboard["id"],
        dataset["id"],
        name="Période invalide",
        spec={
            "aggregation": "sum",
            "column": "Montant",
            "period": {"column": "Date", "granularity": "month", "value": "2026-13"},
        },
    )
    assert bad_period.status_code == 400


def test_recompute_and_dataset_export(client: TestClient, register) -> None:
    headers, data = _csv_account(client, register)
    dashboard = _create_dashboard(client, headers)
    dataset = _add_dataset(client, headers, dashboard["id"], data["document_id"])
    created = _add_kpi(
        client,
        headers,
        dashboard["id"],
        dataset["id"],
        name="Montant total",
        spec={"aggregation": "sum", "column": "Montant"},
    ).json()

    recomputed = client.post(
        f"/api/v1/dashboards/{dashboard['id']}/kpis/{created['id']}/compute",
        headers=headers,
    )
    assert recomputed.status_code == 200, recomputed.text
    assert recomputed.json()["value"] == 3000.0

    export = client.get(
        f"/api/v1/dashboards/{dashboard['id']}/datasets/{dataset['id']}/export",
        headers=headers,
    )
    assert export.status_code == 200
    assert export.headers["content-type"].startswith("text/csv")
    text = export.content.decode("utf-8-sig")
    assert "Region" in text
    assert "Nord" in text

    payload = client.get(
        f"/api/v1/dashboards/{dashboard['id']}/export?format=json", headers=headers
    )
    assert payload.status_code == 200
    body = payload.json()
    assert body["dashboard"]["id"] == dashboard["id"]
    assert body["generator"] == "deterministic-v1"
    assert len(body["kpis"]) == 1
    assert body["kpis"][0]["value"] == 3000.0

    csv_export = client.get(
        f"/api/v1/dashboards/{dashboard['id']}/export?format=csv", headers=headers
    )
    assert csv_export.status_code == 200
    assert csv_export.headers["content-type"].startswith("text/csv")
    csv_text = csv_export.content.decode("utf-8-sig")
    assert "Montant total" in csv_text
    assert "3000" in csv_text


def test_xlsx_dataset_sheet_selection(client: TestClient, register) -> None:
    account = register(email="dash-xlsx@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    content = _xlsx_bytes(
        {
            "Résumé": [["Indicateur", "Valeur"], ["Ventes", 10]],
            "Détail": [
                ["Mois", "Montant"],
                ["Janvier", 400],
                ["Février", 600],
            ],
        }
    )
    document_id = _upload(
        client,
        headers,
        filename="classeur.xlsx",
        content=content,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        title="Classeur",
    )
    dashboard = _create_dashboard(client, headers)
    dataset = _add_dataset(
        client, headers, dashboard["id"], document_id, sheet_name="Détail"
    )
    assert dataset["sheet_name"] == "Détail"
    assert dataset["row_count"] == 2

    kpi = _add_kpi(
        client,
        headers,
        dashboard["id"],
        dataset["id"],
        name="Montant",
        spec={"aggregation": "sum", "column": "Montant"},
    )
    assert kpi.status_code == 201, kpi.text
    assert kpi.json()["value"] == 1000.0


def test_dataset_rejects_non_tabular_document(client: TestClient, register) -> None:
    account = register(email="dash-pdf@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    document_id = _upload(
        client,
        headers,
        filename="note.pdf",
        content=_pdf_bytes("Document sans tableau exploitable"),
        content_type="application/pdf",
    )
    dashboard = _create_dashboard(client, headers)
    response = client.post(
        f"/api/v1/dashboards/{dashboard['id']}/datasets",
        headers=headers,
        json={"document_id": document_id},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "app_error"


def test_dashboard_rbac_and_tenant_isolation(client: TestClient, register) -> None:
    owner = register(email="dash-owner@example.com", organization_name="Dash Team")
    reader = register(email="dash-reader@example.com", organization_name="Reader Home")
    collaborator = register(
        email="dash-collab@example.com", organization_name="Collab Home"
    )
    stranger = register(email="dash-stranger@example.com", organization_name="Other Org")
    owner_headers = _headers(owner["access_token"], owner["organization_id"])
    _add_member(client, owner_headers, "dash-reader@example.com", "reader")
    _add_member(client, owner_headers, "dash-collab@example.com", "collaborator")

    document_id = _upload(
        client,
        owner_headers,
        filename="ventes.csv",
        content=CSV_CONTENT,
        content_type="text/csv",
        title="Ventes RBAC",
    )
    dashboard = _create_dashboard(client, owner_headers)
    dataset = _add_dataset(client, owner_headers, dashboard["id"], document_id)
    kpi = _add_kpi(
        client,
        owner_headers,
        dashboard["id"],
        dataset["id"],
        name="Montant",
        spec={"aggregation": "sum", "column": "Montant"},
    )
    assert kpi.status_code == 201, kpi.text

    reader_headers = _headers(reader["access_token"], owner["organization_id"])
    assert (
        client.get(f"/api/v1/dashboards/{dashboard['id']}", headers=reader_headers).status_code
        == 200
    )
    blocked = client.post(
        "/api/v1/dashboards", headers=reader_headers, json={"title": "Interdit"}
    )
    assert blocked.status_code == 403

    collaborator_headers = _headers(collaborator["access_token"], owner["organization_id"])
    created = client.post(
        "/api/v1/dashboards", headers=collaborator_headers, json={"title": "Collab"}
    )
    assert created.status_code == 201, created.text

    stranger_headers = _headers(stranger["access_token"], stranger["organization_id"])
    assert (
        client.get(
            f"/api/v1/dashboards/{dashboard['id']}", headers=stranger_headers
        ).status_code
        == 404
    )
    foreign_create = client.post(
        f"/api/v1/dashboards/{dashboard['id']}/datasets",
        headers=stranger_headers,
        json={"document_id": document_id},
    )
    assert foreign_create.status_code == 404


def test_delete_dashboard_cascades(client: TestClient, register) -> None:
    headers, data = _csv_account(client, register)
    dashboard = _create_dashboard(client, headers)
    dataset = _add_dataset(client, headers, dashboard["id"], data["document_id"])
    _add_kpi(
        client,
        headers,
        dashboard["id"],
        dataset["id"],
        name="Montant",
        spec={"aggregation": "sum", "column": "Montant"},
    )

    deleted = client.delete(f"/api/v1/dashboards/{dashboard['id']}", headers=headers)
    assert deleted.status_code == 204
    assert (
        client.get(f"/api/v1/dashboards/{dashboard['id']}", headers=headers).status_code
        == 404
    )
    listing = client.get("/api/v1/dashboards", headers=headers)
    assert listing.status_code == 200
    assert listing.json() == []
