import io

from docx import Document


def _auth(client, register, email: str) -> dict[str, str]:
    payload = register(email=email, organization_name="Org")
    return {"Authorization": f"Bearer {payload['access_token']}"}


def _create_resume(client, headers: dict[str, str], title: str = "CV Data") -> dict:
    response = client.post("/api/v1/cv/resumes", json={"title": title}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def _docx_bytes(text: str) -> bytes:
    document = Document()
    for line in text.splitlines():
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_templates_are_exposed(client, register) -> None:
    headers = _auth(client, register, "templates@example.com")
    response = client.get("/api/v1/cv/templates", headers=headers)
    assert response.status_code == 200
    keys = {item["key"] for item in response.json()}
    assert keys == {
        "classic",
        "professional",
        "simple",
        "elegant",
        "luxe",
        "vertical",
        "circular",
        "metro",
        "horizontal",
        "modern",
        "informel",
        "chrono",
    }


def test_cv_crud_isolation_and_export(client, register) -> None:
    owner = _auth(client, register, "owner@example.com")
    other = _auth(client, register, "other@example.com")
    resume = _create_resume(client, owner)
    resume_id = resume["id"]

    assert client.get(f"/api/v1/cv/resumes/{resume_id}", headers=other).status_code == 404

    content = {
        "basics": {
            "first_name": "Jean",
            "last_name": "Dupont",
            "email": "jean@example.com",
            "headline": "Data Analyst",
        },
        "summary": "Analyste orienté produit.",
        "experiences": [{"title": "Data Analyst", "company": "Acme"}],
        "skills": [{"name": "Python", "level": 4}],
    }
    patch = client.patch(
        f"/api/v1/cv/resumes/{resume_id}", json={"content": content}, headers=owner
    )
    assert patch.status_code == 200, patch.text
    body = patch.json()
    assert body["status"] == "complete"
    assert body["content"]["basics"]["first_name"] == "Jean"

    listing = client.get("/api/v1/cv/resumes", headers=owner).json()
    assert len(listing) == 1
    assert listing[0]["id"] == resume_id

    duplicate = client.post(f"/api/v1/cv/resumes/{resume_id}/duplicate", headers=owner)
    assert duplicate.status_code == 201
    assert duplicate.json()["id"] != resume_id

    pdf = client.get(f"/api/v1/cv/resumes/{resume_id}/export?format=pdf", headers=owner)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")

    docx = client.get(f"/api/v1/cv/resumes/{resume_id}/export?format=docx", headers=owner)
    assert docx.status_code == 200
    assert docx.content[:2] == b"PK"

    assert client.delete(f"/api/v1/cv/resumes/{resume_id}", headers=owner).status_code == 204
    assert client.get(f"/api/v1/cv/resumes/{resume_id}", headers=owner).status_code == 404


def test_cv_photo_validation_and_private_access(client, register) -> None:
    owner = _auth(client, register, "photo@example.com")
    other = _auth(client, register, "photo-other@example.com")
    resume_id = _create_resume(client, owner)["id"]

    rejected = client.post(
        f"/api/v1/cv/resumes/{resume_id}/photo",
        files={"file": ("cv.txt", b"hello", "text/plain")},
        headers=owner,
    )
    assert rejected.status_code == 415

    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    uploaded = client.post(
        f"/api/v1/cv/resumes/{resume_id}/photo",
        files={"file": ("photo.png", png, "image/png")},
        headers=owner,
    )
    assert uploaded.status_code == 200, uploaded.text
    assert uploaded.json()["has_photo"] is True

    fetched = client.get(f"/api/v1/cv/resumes/{resume_id}/photo", headers=owner)
    assert fetched.status_code == 200
    assert fetched.content == png

    assert client.get(f"/api/v1/cv/resumes/{resume_id}/photo", headers=other).status_code == 404


def test_cv_import_pdf_docx_and_linkedin(client, register) -> None:
    headers = _auth(client, register, "import@example.com")
    data = _docx_bytes("Jean Dupont\nData Analyst\njean@example.com\nCompétences\nPython, SQL")

    imported = client.post(
        "/api/v1/cv/import",
        files={
            "file": (
                "cv.docx",
                data,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        headers=headers,
    )
    assert imported.status_code == 200, imported.text
    content = imported.json()["content"]
    assert content["basics"]["first_name"] == "Jean"
    assert [skill["name"] for skill in content["skills"]] == ["Python", "SQL"]

    unsupported = client.post(
        "/api/v1/cv/import",
        files={"file": ("cv.txt", b"hello", "text/plain")},
        headers=headers,
    )
    assert unsupported.status_code == 415

    accepted = client.post(
        "/api/v1/cv/import/linkedin",
        json={"url": "https://www.linkedin.com/in/jean-dupont"},
        headers=headers,
    )
    assert accepted.status_code == 200
    assert accepted.json()["mode"] == "pdf_required"

    rejected = client.post(
        "/api/v1/cv/import/linkedin",
        json={"url": "https://example.com/profile"},
        headers=headers,
    )
    assert rejected.status_code == 400


def test_cv_typography_and_personal_details(client, register) -> None:
    owner = _auth(client, register, "typography@example.com")
    response = client.post(
        "/api/v1/cv/resumes",
        json={
            "title": "CV anglais",
            "font_size": 12,
            "line_spacing": 1.4,
            "language": "en",
            "content": {
                "basics": {
                    "first_name": "Jane",
                    "last_name": "Doe",
                    "email": "jane@example.com",
                    "marital_status": "Single",
                    "birth_date": "1992-04",
                    "birth_place": "Lyon",
                    "departement": "Rhône",
                    "region": "Auvergne-Rhône-Alpes",
                },
                "summary": "Product manager.",
                "skills": [{"name": "Roadmapping", "level": 4, "category": "Product"}],
            },
        },
        headers=owner,
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["font_size"] == 12
    assert body["line_spacing"] == 1.4
    assert body["content"]["basics"]["marital_status"] == "Single"
    assert body["content"]["basics"]["birth_place"] == "Lyon"
    assert body["content"]["basics"]["departement"] == "Rhône"
    assert body["content"]["basics"]["region"] == "Auvergne-Rhône-Alpes"

    updated = client.patch(
        f"/api/v1/cv/resumes/{body['id']}",
        json={"font_size": 9, "line_spacing": 1.0},
        headers=owner,
    )
    assert updated.status_code == 200
    assert updated.json()["font_size"] == 9
    assert updated.json()["line_spacing"] == 1.0

    duplicate = client.post(f"/api/v1/cv/resumes/{body['id']}/duplicate", headers=owner)
    assert duplicate.status_code == 201
    assert duplicate.json()["font_size"] == 9
    assert duplicate.json()["line_spacing"] == 1.0

    invalid = client.patch(
        f"/api/v1/cv/resumes/{body['id']}", json={"font_size": 30}, headers=owner
    )
    assert invalid.status_code == 422

    pdf = client.get(f"/api/v1/cv/resumes/{body['id']}/export?format=pdf", headers=owner)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    docx = client.get(f"/api/v1/cv/resumes/{body['id']}/export?format=docx", headers=owner)
    assert docx.status_code == 200 and docx.content[:2] == b"PK"


def _png_bytes(width=200, height=200) -> bytes:
    import struct
    import zlib

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    rows = []
    for y in range(height):
        row = bytearray(b"\x00")
        for x in range(width):
            row.extend(((x * 37 + y * 17) % 256, (x * 11 + y * 53) % 256, (x * 71 + y * 29) % 256))
        rows.append(bytes(row))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(b"".join(rows)))
        + chunk(b"IEND", b"")
    )


def _pdf_bytes(with_photo: bool) -> bytes:
    import fitz

    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Jean Dupont\nData Analyst\njean@example.com")
    if with_photo:
        page.insert_image(fitz.Rect(72, 100, 272, 300), stream=_png_bytes())
    data = document.tobytes()
    document.close()
    return data


def test_cv_import_pdf_extracts_photo(client, register) -> None:
    headers = _auth(client, register, "import-photo@example.com")

    with_photo = client.post(
        "/api/v1/cv/import",
        files={"file": ("cv.pdf", _pdf_bytes(True), "application/pdf")},
        headers=headers,
    )
    assert with_photo.status_code == 200, with_photo.text
    body = with_photo.json()
    assert body["photo_base64"]
    assert body["photo_extension"] in {"png", "jpg", "jpeg"}

    text_only = client.post(
        "/api/v1/cv/import",
        files={"file": ("cv.pdf", _pdf_bytes(False), "application/pdf")},
        headers=headers,
    )
    assert text_only.status_code == 200, text_only.text
    assert text_only.json()["photo_base64"] is None
    assert text_only.json()["photo_extension"] is None


def test_cv_import_accepts_doc(client, register, monkeypatch) -> None:
    from app.services import extraction

    monkeypatch.setitem(
        extraction._EXTRACTORS,
        ".doc",
        lambda path: [
            extraction.ExtractedBlock(text="Jean Dupont\nData Analyst\njean@example.com")
        ],
    )
    headers = _auth(client, register, "import-doc@example.com")

    imported = client.post(
        "/api/v1/cv/import",
        files={"file": ("cv.doc", b"legacy word", "application/msword")},
        headers=headers,
    )

    assert imported.status_code == 200, imported.text
    assert imported.json()["content"]["basics"]["first_name"] == "Jean"
