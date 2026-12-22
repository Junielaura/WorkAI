import io

import docx
import fitz
import openpyxl
from fastapi.testclient import TestClient


def _headers(token: str, org_id: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "X-Organization-Id": org_id,
    }


def _pdf_bytes(text: str = "Rapport trimestriel SmartWork revenus et charges 2026") -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    data = document.tobytes()
    document.close()
    return data


def _docx_bytes(text: str = "Plan d'action commercial et objectifs") -> bytes:
    document = docx.Document()
    document.add_paragraph(text)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _xlsx_bytes() -> bytes:
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Ventes"
    sheet.append(["Mois", "Montant"])
    sheet.append(["Janvier", 1200])
    sheet.append(["Fevrier", 1800])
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
    data: dict | None = None,
):
    return client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": (filename, content, content_type)},
        data=data or {},
    )


def test_upload_pdf_extracts_chunks_with_provenance(client: TestClient, register) -> None:
    account = register(email="doc-pdf@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    response = _upload(
        client,
        headers,
        filename="rapport.pdf",
        content=_pdf_bytes(),
        content_type="application/pdf",
        data={"title": "Rapport trimestriel"},
    )
    assert response.status_code == 201, response.text
    document = response.json()
    assert document["status"] == "ready"
    assert document["chunk_count"] >= 1
    assert document["embedding_status"] == "disabled"
    assert document["title"] == "Rapport trimestriel"

    chunks = client.get(
        f"/api/v1/documents/{document['id']}/chunks", headers=headers
    )
    assert chunks.status_code == 200
    body = chunks.json()
    assert body["total"] >= 1
    first = body["items"][0]
    assert first["page_number"] == 1
    assert "SmartWork" in first["content"]
    assert "embedding" not in first

    download = client.get(
        f"/api/v1/documents/{document['id']}/download", headers=headers
    )
    assert download.status_code == 200
    assert download.content.startswith(b"%PDF")


def test_upload_docx_and_xlsx(client: TestClient, register) -> None:
    account = register(email="doc-office@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    docx_response = _upload(
        client,
        headers,
        filename="plan.docx",
        content=_docx_bytes(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    assert docx_response.status_code == 201, docx_response.text
    assert docx_response.json()["status"] == "ready"
    assert docx_response.json()["extension"] == ".docx"

    xlsx_response = _upload(
        client,
        headers,
        filename="ventes.xlsx",
        content=_xlsx_bytes(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    assert xlsx_response.status_code == 201, xlsx_response.text
    xlsx_document = xlsx_response.json()
    assert xlsx_document["status"] == "ready"

    chunks = client.get(
        f"/api/v1/documents/{xlsx_document['id']}/chunks", headers=headers
    ).json()
    assert chunks["total"] >= 1
    assert chunks["items"][0]["sheet_name"] == "Ventes"


def test_upload_rejects_unsupported_or_mismatched_type(
    client: TestClient, register
) -> None:
    account = register(email="doc-bad@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    unsupported = _upload(
        client,
        headers,
        filename="script.exe",
        content=b"MZ...",
        content_type="application/octet-stream",
    )
    assert unsupported.status_code == 415
    assert unsupported.json()["error"]["code"] == "unsupported_media_type"

    mismatched = _upload(
        client,
        headers,
        filename="fake.pdf",
        content=b"not a real pdf",
        content_type="application/pdf",
    )
    assert mismatched.status_code == 415


def test_upload_enforces_size_limit(client: TestClient, register, monkeypatch) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_MB", 1)
    account = register(email="doc-big@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    payload = b"%PDF-1.4\n" + b"0" * (1024 * 1024 + 64)
    response = _upload(
        client,
        headers,
        filename="big.pdf",
        content=payload,
        content_type="application/pdf",
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"


def test_reader_cannot_upload_but_can_read(client: TestClient, register) -> None:
    owner = register(email="doc-owner@example.com", organization_name="Docs Team")
    reader = register(email="doc-reader@example.com", organization_name="Reader Home")

    added = client.post(
        "/api/v1/organizations/current/members",
        headers=_headers(owner["access_token"], owner["organization_id"]),
        json={"email": "doc-reader@example.com", "role": "reader"},
    )
    assert added.status_code == 201, added.text

    owner_headers = _headers(owner["access_token"], owner["organization_id"])
    uploaded = _upload(
        client,
        owner_headers,
        filename="shared.pdf",
        content=_pdf_bytes(),
        content_type="application/pdf",
    )
    assert uploaded.status_code == 201
    document_id = uploaded.json()["id"]

    reader_headers = _headers(reader["access_token"], owner["organization_id"])
    assert (
        client.get(f"/api/v1/documents/{document_id}", headers=reader_headers).status_code
        == 200
    )
    denied = _upload(
        client,
        reader_headers,
        filename="blocked.pdf",
        content=_pdf_bytes(),
        content_type="application/pdf",
    )
    assert denied.status_code == 403


def test_tenant_isolation_hides_foreign_documents(client: TestClient, register) -> None:
    owner_a = register(email="doc-a@example.com", organization_name="Org Doc A")
    owner_b = register(email="doc-b@example.com", organization_name="Org Doc B")

    uploaded = _upload(
        client,
        _headers(owner_a["access_token"], owner_a["organization_id"]),
        filename="private.pdf",
        content=_pdf_bytes(),
        content_type="application/pdf",
    )
    assert uploaded.status_code == 201
    document_id = uploaded.json()["id"]

    foreign = client.get(
        f"/api/v1/documents/{document_id}",
        headers=_headers(owner_b["access_token"], owner_b["organization_id"]),
    )
    assert foreign.status_code == 404

    listing = client.get(
        "/api/v1/documents",
        headers=_headers(owner_b["access_token"], owner_b["organization_id"]),
    )
    assert listing.status_code == 200
    assert listing.json()["total"] == 0


def test_search_returns_sourced_chunks(client: TestClient, register) -> None:
    account = register(email="doc-search@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    uploaded = _upload(
        client,
        headers,
        filename="revenus.pdf",
        content=_pdf_bytes("Le chiffre d'affaires revenus progresse fortement"),
        content_type="application/pdf",
    )
    assert uploaded.status_code == 201

    response = client.post(
        "/api/v1/documents/search",
        headers=headers,
        json={"query": "revenus"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mode"] == "lexical"
    assert body["results"]
    top = body["results"][0]
    assert top["document_id"] == uploaded.json()["id"]
    assert top["page_number"] == 1
    assert "revenus" in top["content"].lower()


def test_collections_and_document_filter(client: TestClient, register) -> None:
    account = register(email="doc-collection@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    created = client.post(
        "/api/v1/collections",
        headers=headers,
        json={"name": "Finance", "description": "Documents financiers"},
    )
    assert created.status_code == 201, created.text
    collection_id = created.json()["id"]

    duplicate = client.post(
        "/api/v1/collections", headers=headers, json={"name": "finance"}
    )
    assert duplicate.status_code == 409

    uploaded = _upload(
        client,
        headers,
        filename="fin.pdf",
        content=_pdf_bytes(),
        content_type="application/pdf",
        data={"collection_id": collection_id},
    )
    assert uploaded.status_code == 201, uploaded.text
    assert uploaded.json()["collection_id"] == collection_id

    filtered = client.get(
        f"/api/v1/documents?collection_id={collection_id}", headers=headers
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1

    listed = client.get("/api/v1/collections", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1


def test_add_version_and_reindex(client: TestClient, register) -> None:
    account = register(email="doc-version@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    uploaded = _upload(
        client,
        headers,
        filename="v1.pdf",
        content=_pdf_bytes("Version initiale du rapport"),
        content_type="application/pdf",
    )
    assert uploaded.status_code == 201
    document_id = uploaded.json()["id"]

    new_version = client.post(
        f"/api/v1/documents/{document_id}/versions",
        headers=headers,
        files={
            "file": (
                "v2.pdf",
                _pdf_bytes("Version deux du rapport avec nouveaux revenus"),
                "application/pdf",
            )
        },
    )
    assert new_version.status_code == 201, new_version.text
    assert new_version.json()["status"] == "ready"

    versions = client.get(
        f"/api/v1/documents/{document_id}/versions", headers=headers
    )
    assert versions.status_code == 200
    assert [item["version_number"] for item in versions.json()] == [1, 2]

    chunks = client.get(
        f"/api/v1/documents/{document_id}/chunks", headers=headers
    ).json()
    assert chunks["total"] >= 1
    assert "deux" in chunks["items"][0]["content"].lower()

    reindexed = client.post(
        f"/api/v1/documents/{document_id}/reindex", headers=headers
    )
    assert reindexed.status_code == 200
    assert reindexed.json()["status"] == "ready"


def test_delete_document(client: TestClient, register) -> None:
    account = register(email="doc-delete@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    uploaded = _upload(
        client,
        headers,
        filename="temp.pdf",
        content=_pdf_bytes(),
        content_type="application/pdf",
    )
    assert uploaded.status_code == 201
    document_id = uploaded.json()["id"]

    deleted = client.delete(f"/api/v1/documents/{document_id}", headers=headers)
    assert deleted.status_code == 204

    missing = client.get(f"/api/v1/documents/{document_id}", headers=headers)
    assert missing.status_code == 404


def test_document_is_classified_and_user_can_correct_it(
    client: TestClient, register
) -> None:
    account = register(email="doc-classify@example.com")
    headers = _headers(account["access_token"], account["organization_id"])

    response = _upload(
        client,
        headers,
        filename="facture-fournisseur.pdf",
        content=_pdf_bytes("Facture n° 2026-001 total à payer 1200 euros"),
        content_type="application/pdf",
        data={"title": "Facture fournisseur"},
    )
    assert response.status_code == 201, response.text
    document = response.json()
    assert document["document_type"] in {"invoice", "report", "other"}
    assert 0.0 <= document["classification_confidence"] <= 1.0

    corrected = client.patch(
        f"/api/v1/documents/{document['id']}/classification",
        headers=headers,
        json={"document_type": "report"},
    )
    assert corrected.status_code == 200, corrected.text
    assert corrected.json()["document_type"] == "report"
    assert corrected.json()["classification_confidence"] == 1.0

    stranger = register(email="doc-classify-other@example.com", organization_name="Other")
    foreign_headers = _headers(stranger["access_token"], stranger["organization_id"])
    forbidden = client.patch(
        f"/api/v1/documents/{document['id']}/classification",
        headers=foreign_headers,
        json={"document_type": "invoice"},
    )
    assert forbidden.status_code == 404


def test_document_retry_after_transient_failure(
    client: TestClient, register, monkeypatch
) -> None:
    import app.modules.documents.service as documents_service

    original_extract = documents_service.extract_blocks
    calls = {"count": 0}

    def flaky_extract(path, extension):
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("transient extraction failure")
        return original_extract(path, extension)

    monkeypatch.setattr(documents_service, "extract_blocks", flaky_extract)

    account = register(email="doc-retry@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    response = _upload(
        client,
        headers,
        filename="plan.docx",
        content=_docx_bytes(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    document = response.json()
    assert document["status"] == "failed"
    document_id = document["id"]

    retried = client.post(f"/api/v1/documents/{document_id}/retry", headers=headers)
    assert retried.status_code == 200, retried.text
    assert retried.json()["status"] == "ready"

    blocked = client.post(f"/api/v1/documents/{document_id}/cancel", headers=headers)
    assert blocked.status_code == 400


def test_document_cancel_while_processing(
    client: TestClient, register, monkeypatch
) -> None:
    def stalled_process(db, document, version):
        document.status = "processing"
        version.status = "processing"
        db.flush()

    monkeypatch.setattr(
        "app.modules.documents.service.process_version", stalled_process
    )

    account = register(email="doc-cancel@example.com")
    headers = _headers(account["access_token"], account["organization_id"])
    response = _upload(
        client,
        headers,
        filename="plan.docx",
        content=_docx_bytes(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    assert response.status_code == 201, response.text
    document = response.json()
    assert document["status"] == "processing"

    cancelled = client.post(
        f"/api/v1/documents/{document['id']}/cancel", headers=headers
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["chunk_count"] == 0
