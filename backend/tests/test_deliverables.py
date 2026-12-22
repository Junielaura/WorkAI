import io
import zipfile

import fitz
import openpyxl
from fastapi.testclient import TestClient
from openpyxl import Workbook

MIME = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}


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


def _xlsx_bytes(rows: list[list[object]]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Ventes"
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


def _create(
    client: TestClient,
    headers: dict[str, str],
    *,
    template_key: str,
    fmt: str,
    document_ids: list[str],
    title: str = "Livrable de test",
    instruction: str | None = None,
):
    return client.post(
        "/api/v1/deliverables",
        headers=headers,
        json={
            "title": title,
            "template_key": template_key,
            "format": fmt,
            "document_ids": document_ids,
            "instruction": instruction,
        },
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


def test_templates_and_all_formats(client: TestClient, register) -> None:
    account = register(email="deliv-formats@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    document_id = _upload(
        client,
        headers,
        filename="rapport.pdf",
        content=_pdf_bytes("Synthèse revenus et charges de l'exercice 2026"),
        content_type="application/pdf",
        title="Rapport annuel",
    )

    templates = client.get("/api/v1/deliverables/templates", headers=headers)
    assert templates.status_code == 200
    catalog = templates.json()
    assert {item["key"] for item in catalog} == {
        "executive_brief",
        "activity_report",
        "data_workbook",
        "presentation",
    }
    assert all(set(item["formats"]) == {"docx", "pdf", "xlsx", "pptx"} for item in catalog)

    for fmt in MIME:
        created = _create(
            client,
            headers,
            template_key="executive_brief",
            fmt=fmt,
            document_ids=[document_id],
            title="Synthèse revenus",
        )
        assert created.status_code == 201, created.text
        deliverable = created.json()
        assert deliverable["status"] == "draft"
        assert deliverable["current_version"] == 1
        assert len(deliverable["versions"]) == 1
        assert deliverable["versions"][0]["format"] == fmt
        assert deliverable["versions"][0]["generator"] == "deterministic-v1"

        preview = client.get(
            f"/api/v1/deliverables/{deliverable['id']}/preview", headers=headers
        )
        assert preview.status_code == 200
        spec = preview.json()["spec"]
        assert spec["template"]["key"] == "executive_brief"
        assert spec["generator"]["provider"] == "deterministic"
        assert spec["sources"]
        assert spec["sources"][0]["document_id"] == document_id
        assert spec["sources"][0]["page_number"] == 1

        download = client.get(
            f"/api/v1/deliverables/{deliverable['id']}/download", headers=headers
        )
        assert download.status_code == 200
        assert download.headers["content-type"].startswith(MIME[fmt])
        content = download.content
        if fmt == "pdf":
            assert content.startswith(b"%PDF")
            with fitz.open(stream=content, filetype="pdf") as pdf:
                assert "Synth" in "".join(page.get_text() for page in pdf)
        elif fmt == "docx":
            assert content.startswith(b"PK")
            xml = zipfile.ZipFile(io.BytesIO(content)).read("word/document.xml").decode()
            assert "Synth" in xml
        elif fmt == "xlsx":
            workbook = openpyxl.load_workbook(io.BytesIO(content))
            assert workbook["Synthèse"]["A1"].value == "Synthèse revenus"
        elif fmt == "pptx":
            assert content.startswith(b"PK")
            slide = zipfile.ZipFile(io.BytesIO(content)).read("ppt/slides/slide1.xml").decode()
            assert "Synth" in slide


def test_numeric_aggregates_are_deterministic(client: TestClient, register) -> None:
    account = register(email="deliv-numbers@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    xlsx_id = _upload(
        client,
        headers,
        filename="ventes.xlsx",
        content=_xlsx_bytes([["Mois", "Montant"], ["Janvier", 1200], ["Fevrier", 1800]]),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        title="Ventes 2026",
    )
    csv_id = _upload(
        client,
        headers,
        filename="commandes.csv",
        content=b"Mois;Montant\nMars;300\nAvril;700\n",
        content_type="text/csv",
        title="Commandes 2026",
    )

    created = _create(
        client,
        headers,
        template_key="data_workbook",
        fmt="docx",
        document_ids=[xlsx_id, csv_id],
        title="Classeur ventes",
    )
    assert created.status_code == 201, created.text
    deliverable_id = created.json()["id"]

    preview = client.get(
        f"/api/v1/deliverables/{deliverable_id}/preview", headers=headers
    ).json()["spec"]
    figures = next(
        section for section in preview["sections"] if section["key"] == "key_figures"
    )
    rows = figures["rows"]
    xlsx_row = next(row for row in rows if "Ventes 2026" in row[0] and row[1] == "Montant")
    assert xlsx_row[2] == 2
    assert xlsx_row[3] == 3000.0
    assert xlsx_row[4] == 1500.0
    assert xlsx_row[5] == 1200.0
    assert xlsx_row[6] == 1800.0
    csv_row = next(row for row in rows if "Commandes 2026" in row[0] and row[1] == "Montant")
    assert csv_row[3] == 1000.0
    assert csv_row[4] == 500.0

    download = client.get(
        f"/api/v1/deliverables/{deliverable_id}/download", headers=headers
    )
    xml = zipfile.ZipFile(io.BytesIO(download.content)).read("word/document.xml").decode()
    assert "Montant" in xml
    assert "3000" in xml

    regenerated = client.post(
        f"/api/v1/deliverables/{deliverable_id}/regenerate",
        headers=headers,
        json={},
    )
    assert regenerated.status_code == 200, regenerated.text
    assert regenerated.json()["current_version"] == 2

    v2 = client.get(
        f"/api/v1/deliverables/{deliverable_id}/preview?version_number=2", headers=headers
    ).json()["spec"]
    figures_v2 = next(
        section for section in v2["sections"] if section["key"] == "key_figures"
    )
    assert figures_v2["rows"] == rows

    old = client.get(
        f"/api/v1/deliverables/{deliverable_id}/download?version_number=1",
        headers=headers,
    )
    assert old.status_code == 200
    assert old.content.startswith(b"PK")


def test_partial_regeneration_and_manual_edits(client: TestClient, register) -> None:
    account = register(email="deliv-regenerate@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    document_id = _upload(
        client,
        headers,
        filename="note.pdf",
        content=_pdf_bytes("Le chiffre d'affaires revenus progresse de 12% en 2026"),
        content_type="application/pdf",
        title="Note revenus",
    )
    created = _create(
        client,
        headers,
        template_key="executive_brief",
        fmt="docx",
        document_ids=[document_id],
        title="Note initiale",
    )
    assert created.status_code == 201, created.text
    deliverable_id = created.json()["id"]

    preview = client.get(
        f"/api/v1/deliverables/{deliverable_id}/preview", headers=headers
    ).json()["spec"]
    source_count = len(preview["sources"])
    assert source_count >= 1

    edited = client.post(
        f"/api/v1/deliverables/{deliverable_id}/regenerate",
        headers=headers,
        json={
            "section_keys": ["key_points"],
            "edits": {"context": "Contexte révisé manuellement, sans chiffre ajouté."},
        },
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["current_version"] == 2

    preview_v2 = client.get(
        f"/api/v1/deliverables/{deliverable_id}/preview?version_number=2",
        headers=headers,
    ).json()["spec"]
    sections = {section["key"]: section for section in preview_v2["sections"]}
    assert sections["context"]["body"] == "Contexte révisé manuellement, sans chiffre ajouté."
    assert sections["context"]["kind"] == "paragraph"
    assert sections["key_points"]["bullets"]
    assert len(preview_v2["sources"]) == source_count

    invalid = client.post(
        f"/api/v1/deliverables/{deliverable_id}/regenerate",
        headers=headers,
        json={"section_keys": ["inconnue"]},
    )
    assert invalid.status_code == 400
    assert invalid.json()["error"]["code"] == "app_error"

    converted = client.post(
        f"/api/v1/deliverables/{deliverable_id}/regenerate",
        headers=headers,
        json={"format": "pdf"},
    )
    assert converted.status_code == 200, converted.text
    assert converted.json()["current_version"] == 3
    assert converted.json()["format"] == "pdf"
    pdf = client.get(
        f"/api/v1/deliverables/{deliverable_id}/download", headers=headers
    )
    assert pdf.content.startswith(b"%PDF")


def test_approval_workflow_traces_reviewer(client: TestClient, register) -> None:
    owner = register(email="deliv-review-owner@example.com", organization_name="Rev Team")
    validator = register(email="deliv-review-validator@example.com", organization_name="Rev Home")
    owner_headers = _headers(owner["access_token"], owner["organization_id"])
    _add_member(client, owner_headers, "deliv-review-validator@example.com", "validator")
    document_id = _upload(
        client,
        owner_headers,
        filename="activite.pdf",
        content=_pdf_bytes("Rapport d'activité revenus et charges 2026"),
        content_type="application/pdf",
        title="Activité 2026",
    )

    created = _create(
        client,
        owner_headers,
        template_key="activity_report",
        fmt="docx",
        document_ids=[document_id],
        title="Rapport d'activité 2026",
    )
    assert created.status_code == 201, created.text
    deliverable = created.json()
    assert deliverable["status"] == "awaiting_approval"
    assert deliverable["versions"][0]["status"] == "draft"
    deliverable_id = deliverable["id"]

    validator_headers = _headers(validator["access_token"], owner["organization_id"])
    approved = client.post(
        f"/api/v1/deliverables/{deliverable_id}/approve", headers=validator_headers
    )
    assert approved.status_code == 200, approved.text
    approved_body = approved.json()
    assert approved_body["status"] == "approved"
    assert approved_body["versions"][0]["status"] == "approved"
    assert approved_body["versions"][0]["reviewed_by"] == validator["user_id"]

    regenerated = client.post(
        f"/api/v1/deliverables/{deliverable_id}/regenerate",
        headers=owner_headers,
        json={},
    )
    assert regenerated.status_code == 200, regenerated.text
    assert regenerated.json()["status"] == "awaiting_approval"
    assert regenerated.json()["versions"][-1]["status"] == "draft"

    rejected = client.post(
        f"/api/v1/deliverables/{deliverable_id}/reject", headers=validator_headers
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "rejected"
    assert rejected.json()["versions"][-1]["status"] == "rejected"


def test_deliverable_rbac_and_tenant_isolation(client: TestClient, register) -> None:
    owner = register(email="deliv-rbac-owner@example.com", organization_name="Deliv Team")
    reader = register(email="deliv-rbac-reader@example.com", organization_name="Reader Home")
    collaborator = register(
        email="deliv-rbac-collab@example.com", organization_name="Collab Home"
    )
    stranger = register(email="deliv-rbac-stranger@example.com", organization_name="Other Org")
    owner_headers = _headers(owner["access_token"], owner["organization_id"])
    _add_member(client, owner_headers, "deliv-rbac-reader@example.com", "reader")
    _add_member(client, owner_headers, "deliv-rbac-collab@example.com", "collaborator")
    document_id = _upload(
        client,
        owner_headers,
        filename="rbac.pdf",
        content=_pdf_bytes("Données de référence 2026"),
        content_type="application/pdf",
        title="Référence",
    )

    created = _create(
        client,
        owner_headers,
        template_key="executive_brief",
        fmt="docx",
        document_ids=[document_id],
    )
    assert created.status_code == 201, created.text
    deliverable_id = created.json()["id"]

    reader_headers = _headers(reader["access_token"], owner["organization_id"])
    assert (
        client.get("/api/v1/deliverables/templates", headers=reader_headers).status_code
        == 200
    )
    assert (
        _create(
            client,
            reader_headers,
            template_key="executive_brief",
            fmt="docx",
            document_ids=[document_id],
        ).status_code
        == 403
    )
    assert (
        client.get(f"/api/v1/deliverables/{deliverable_id}", headers=reader_headers).status_code
        == 200
    )
    assert (
        client.get(
            f"/api/v1/deliverables/{deliverable_id}/download", headers=reader_headers
        ).status_code
        == 200
    )

    collaborator_headers = _headers(collaborator["access_token"], owner["organization_id"])
    collab_created = _create(
        client,
        collaborator_headers,
        template_key="activity_report",
        fmt="docx",
        document_ids=[document_id],
    )
    assert collab_created.status_code == 201, collab_created.text
    assert (
        client.post(
            f"/api/v1/deliverables/{collab_created.json()['id']}/approve",
            headers=collaborator_headers,
        ).status_code
        == 403
    )

    stranger_headers = _headers(stranger["access_token"], stranger["organization_id"])
    assert (
        client.get(
            f"/api/v1/deliverables/{deliverable_id}", headers=stranger_headers
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/deliverables/{deliverable_id}/preview", headers=stranger_headers
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/deliverables/{deliverable_id}/download", headers=stranger_headers
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/deliverables/{deliverable_id}/regenerate",
            headers=stranger_headers,
            json={},
        ).status_code
        == 404
    )
    foreign_source = _create(
        client,
        stranger_headers,
        template_key="executive_brief",
        fmt="docx",
        document_ids=[document_id],
    )
    assert foreign_source.status_code == 404


def test_no_numeric_source_never_invents_figures(client: TestClient, register) -> None:
    account = register(email="deliv-nodata@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    document_id = _upload(
        client,
        headers,
        filename="texte.pdf",
        content=_pdf_bytes("Compte rendu qualitatif sans tableau de chiffres"),
        content_type="application/pdf",
    )
    created = _create(
        client,
        headers,
        template_key="activity_report",
        fmt="docx",
        document_ids=[document_id],
    )
    assert created.status_code == 201, created.text
    spec = client.get(
        f"/api/v1/deliverables/{created.json()['id']}/preview", headers=headers
    ).json()["spec"]
    figures = next(
        section for section in spec["sections"] if section["key"] == "key_figures"
    )
    assert figures["rows"] == []
    assert "Aucune donnée numérique" in figures["body"]


def test_delete_deliverable(client: TestClient, register) -> None:
    account = register(email="deliv-delete@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    document_id = _upload(
        client,
        headers,
        filename="suppr.pdf",
        content=_pdf_bytes("Document à supprimer"),
        content_type="application/pdf",
    )
    created = _create(
        client,
        headers,
        template_key="executive_brief",
        fmt="pdf",
        document_ids=[document_id],
    )
    assert created.status_code == 201, created.text
    deliverable_id = created.json()["id"]

    deleted = client.delete(f"/api/v1/deliverables/{deliverable_id}", headers=headers)
    assert deleted.status_code == 204
    assert (
        client.get(f"/api/v1/deliverables/{deliverable_id}", headers=headers).status_code
        == 404
    )
    listing = client.get("/api/v1/deliverables", headers=headers)
    assert listing.status_code == 200
    assert listing.json() == []
