import io

import fitz
from docx import Document


def _auth(client, register, email: str) -> dict[str, str]:
    payload = register(email=email, organization_name="Org")
    return {"Authorization": f"Bearer {payload['access_token']}"}


def _create_letter(client, headers: dict[str, str], **extra) -> dict:
    payload = {
        "title": "Lettre pour Acme",
        "recipient_name": "Mme Martin",
        "recipient_company": "Acme",
        "recipient_address": "10 rue de la Paix, 75002 Paris",
        "job_title": "Data Analyst",
        "city": "Lyon",
        "body": "Bonjour,\n\nJe vous écris pour le poste.\n\nCordialement.",
    }
    payload.update(extra)
    response = client.post("/api/v1/cv/cover-letters", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def _pdf_text(data: bytes) -> str:
    document = fitz.open(stream=data, filetype="pdf")
    try:
        return "\n".join(page.get_text() for page in document)
    finally:
        document.close()


def _docx_text(data: bytes) -> str:
    document = Document(io.BytesIO(data))
    return "\n".join(paragraph.text for paragraph in document.paragraphs)


def test_cover_letter_crud_isolation_and_partial_update(client, register) -> None:
    owner = _auth(client, register, "cl-owner@example.com")
    other = _auth(client, register, "cl-other@example.com")
    letter = _create_letter(client, owner)
    letter_id = letter["id"]

    assert letter["recipient_name"] == "Mme Martin"
    assert letter["recipient_company"] == "Acme"
    assert letter["job_title"] == "Data Analyst"
    assert letter["city"] == "Lyon"
    assert letter["template_key"] == "classic"
    assert letter["created_at"] and letter["updated_at"]

    fetched = client.get(f"/api/v1/cv/cover-letters/{letter_id}", headers=owner)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == letter_id

    listing = client.get("/api/v1/cv/cover-letters", headers=owner).json()
    assert [item["id"] for item in listing] == [letter_id]
    assert listing[0]["title"] == "Lettre pour Acme"
    assert listing[0]["job_title"] == "Data Analyst"

    # autre utilisateur → 404 partout
    assert client.get(f"/api/v1/cv/cover-letters/{letter_id}", headers=other).status_code == 404
    assert (
        client.patch(
            f"/api/v1/cv/cover-letters/{letter_id}", json={"city": "Paris"}, headers=other
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/cv/cover-letters/{letter_id}", headers=other).status_code == 404
    assert (
        client.get(
            f"/api/v1/cv/cover-letters/{letter_id}/export?format=pdf", headers=other
        ).status_code
        == 404
    )
    assert (
        client.post(f"/api/v1/cv/cover-letters/{letter_id}/duplicate", headers=other).status_code
        == 404
    )

    # update partiel conserve les autres champs
    patched = client.patch(
        f"/api/v1/cv/cover-letters/{letter_id}", json={"city": "Paris"}, headers=owner
    )
    assert patched.status_code == 200, patched.text
    body = patched.json()
    assert body["city"] == "Paris"
    assert body["recipient_name"] == "Mme Martin"
    assert body["job_title"] == "Data Analyst"
    assert body["body"] == letter["body"]

    duplicate = client.post(f"/api/v1/cv/cover-letters/{letter_id}/duplicate", headers=owner)
    assert duplicate.status_code == 201, duplicate.text
    assert duplicate.json()["id"] != letter_id
    assert duplicate.json()["recipient_name"] == "Mme Martin"

    assert client.delete(f"/api/v1/cv/cover-letters/{letter_id}", headers=owner).status_code == 204
    assert client.get(f"/api/v1/cv/cover-letters/{letter_id}", headers=owner).status_code == 404


def test_cover_letter_defaults(client, register) -> None:
    owner = _auth(client, register, "cl-defaults@example.com")
    response = client.post("/api/v1/cv/cover-letters", json={}, headers=owner)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["title"] == "Lettre de motivation"
    assert body["template_key"] == "classic"
    assert body["accent_color"] == "#2563EB"
    assert body["font_family"] == "helvetica"
    assert body["resume_id"] is None


def test_cover_letter_export_pdf_and_docx_content(client, register) -> None:
    owner = _auth(client, register, "cl-export@example.com")
    # lier un CV pour que l'expéditeur apparaisse dans le rendu
    resume = client.post(
        "/api/v1/cv/resumes",
        json={
            "title": "CV Jean",
            "content": {
                "basics": {
                    "first_name": "Jean",
                    "last_name": "Dupont",
                    "email": "jean@example.com",
                    "phone": "0601020304",
                    "address": "5 avenue des Lilas",
                    "city": "Lyon",
                }
            },
        },
        headers=owner,
    )
    assert resume.status_code == 201, resume.text
    letter = _create_letter(client, owner, resume_id=resume.json()["id"])

    pdf = client.get(f"/api/v1/cv/cover-letters/{letter['id']}/export?format=pdf", headers=owner)
    assert pdf.status_code == 200, pdf.text
    assert pdf.content.startswith(b"%PDF")
    text = _pdf_text(pdf.content)
    assert "Mme Martin" in text
    assert "Acme" in text
    assert "Veuillez agréer" in text
    assert "Jean Dupont" in text
    assert "Objet" in text and "Data Analyst" in text

    docx = client.get(f"/api/v1/cv/cover-letters/{letter['id']}/export?format=docx", headers=owner)
    assert docx.status_code == 200, docx.text
    assert docx.content[:2] == b"PK"
    docx_text = _docx_text(docx.content)
    assert "Mme Martin" in docx_text
    assert "Veuillez agréer" in docx_text


def test_cover_letter_foreign_resume_id_returns_404(client, register) -> None:
    owner = _auth(client, register, "cl-owner2@example.com")
    other = _auth(client, register, "cl-other2@example.com")
    resume = client.post("/api/v1/cv/resumes", json={"title": "CV Autre"}, headers=other)
    assert resume.status_code == 201, resume.text

    response = client.post(
        "/api/v1/cv/cover-letters",
        json={"resume_id": resume.json()["id"], "body": "Bonjour"},
        headers=owner,
    )
    assert response.status_code == 404, response.text

    # patch vers un CV étranger → 404 aussi
    letter = _create_letter(client, owner)
    patched = client.patch(
        f"/api/v1/cv/cover-letters/{letter['id']}",
        json={"resume_id": resume.json()["id"]},
        headers=owner,
    )
    assert patched.status_code == 404, patched.text


def _create_en_resume(client, headers: dict[str, str]) -> dict:
    response = client.post(
        "/api/v1/cv/resumes",
        json={
            "title": "English CV",
            "language": "en",
            "content": {
                "basics": {
                    "first_name": "Jane",
                    "last_name": "Doe",
                    "email": "jane@example.com",
                }
            },
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_cover_letter_inherits_resume_language_and_localizes_render(client, register) -> None:
    owner = _auth(client, register, "cl-en@example.com")
    resume = _create_en_resume(client, owner)
    # pas de language explicite → hérite du CV lié ("en")
    letter = _create_letter(client, owner, resume_id=resume["id"], body="Hello,\n\nI apply.")
    assert letter["language"] == "en"

    pdf = client.get(f"/api/v1/cv/cover-letters/{letter['id']}/export?format=pdf", headers=owner)
    assert pdf.status_code == 200, pdf.text
    text = _pdf_text(pdf.content)
    assert "Subject: Application for the Data Analyst position" in text
    assert "Yours faithfully" in text
    assert "Veuillez agréer" not in text
    assert "Objet :" not in text

    docx = client.get(f"/api/v1/cv/cover-letters/{letter['id']}/export?format=docx", headers=owner)
    assert docx.status_code == 200, docx.text
    docx_text = _docx_text(docx.content)
    assert "Subject: Application for the Data Analyst position" in docx_text
    assert "Yours faithfully" in docx_text
    assert "Veuillez agréer" not in docx_text


def test_cover_letter_explicit_language_wins_over_resume(client, register) -> None:
    owner = _auth(client, register, "cl-en-explicit@example.com")
    resume = _create_en_resume(client, owner)
    letter = _create_letter(client, owner, resume_id=resume["id"], language="fr")
    assert letter["language"] == "fr"

    docx = client.get(f"/api/v1/cv/cover-letters/{letter['id']}/export?format=docx", headers=owner)
    assert docx.status_code == 200, docx.text
    docx_text = _docx_text(docx.content)
    assert "Objet : Candidature au poste de Data Analyst" in docx_text
    assert "Veuillez agréer" in docx_text
    assert "Yours faithfully" not in docx_text


def test_cover_letter_duplicate_preserves_owned_link_and_survives_unlink(
    client, register
) -> None:
    owner = _auth(client, register, "cl-dup@example.com")
    resume = _create_en_resume(client, owner)
    letter = _create_letter(client, owner, resume_id=resume["id"])

    duplicate = client.post(f"/api/v1/cv/cover-letters/{letter['id']}/duplicate", headers=owner)
    assert duplicate.status_code == 201, duplicate.text
    assert duplicate.json()["resume_id"] == resume["id"]

    # après déliaison explicite, duplicate ne crashe pas et resume_id reste None
    unlinked = client.patch(
        f"/api/v1/cv/cover-letters/{letter['id']}", json={"resume_id": None}, headers=owner
    )
    assert unlinked.status_code == 200, unlinked.text
    assert unlinked.json()["resume_id"] is None
    duplicate2 = client.post(f"/api/v1/cv/cover-letters/{letter['id']}/duplicate", headers=owner)
    assert duplicate2.status_code == 201, duplicate2.text
    assert duplicate2.json()["resume_id"] is None


def test_cover_letter_ui_flow_link_then_language_renders_in_english(client, register) -> None:
    # Miroir du flux UI réel : création sans CV lié (titre seul), puis liaison
    # du CV via PATCH avec la langue reprise du CV — l'héritage backend à la
    # création ne peut pas s'appliquer dans ce flux.
    owner = _auth(client, register, "cl-ui-flow@example.com")
    resume = _create_en_resume(client, owner)

    created = client.post(
        "/api/v1/cv/cover-letters",
        json={"title": "Lettre pour Acme", "job_title": "Data Analyst", "body": "Hello."},
        headers=owner,
    )
    assert created.status_code == 201, created.text
    letter = created.json()
    assert letter["resume_id"] is None
    assert letter["language"] == "fr"

    patched = client.patch(
        f"/api/v1/cv/cover-letters/{letter['id']}",
        json={"resume_id": resume["id"], "language": "en"},
        headers=owner,
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["resume_id"] == resume["id"]
    assert patched.json()["language"] == "en"

    docx = client.get(
        f"/api/v1/cv/cover-letters/{letter['id']}/export?format=docx", headers=owner
    )
    assert docx.status_code == 200, docx.text
    text = _docx_text(docx.content)
    assert "Subject: Application for the Data Analyst position" in text
    assert "Yours faithfully" in text
    assert "Veuillez agréer" not in text
    assert "Objet" not in text
