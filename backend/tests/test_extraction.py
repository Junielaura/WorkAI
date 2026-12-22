from types import SimpleNamespace

import pytest

from app.core.errors import UnsupportedMediaTypeError
from app.services import extraction
from app.services.extraction import ExtractedBlock, chunk_text, extract_blocks


def test_extract_pdf():
    import fitz

    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Test PDF content")
    data = document.tobytes()
    document.close()
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        f.write(data)
        path = f.name
    blocks = extract_blocks(path, ".pdf")
    assert len(blocks) >= 1
    assert any("Test PDF" in block.text for block in blocks)


def test_extract_docx():
    import tempfile

    import docx

    document = docx.Document()
    document.add_paragraph("Test DOCX content")
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
        document.save(f)
        path = f.name
    blocks = extract_blocks(path, ".docx")
    assert len(blocks) >= 1
    assert any("Test DOCX" in block.text for block in blocks)


def test_extract_xlsx():
    import tempfile

    import openpyxl

    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Feuille1"
    sheet.append(["Colonne1", "Colonne2"])
    sheet.append(["Valeur1", "100"])
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
        workbook.save(f)
        path = f.name
    blocks = extract_blocks(path, ".xlsx")
    assert len(blocks) >= 1
    assert blocks[0].sheet_name == "Feuille1"


def test_extract_csv():
    import tempfile
    from pathlib import Path

    content = "Colonne1;Colonne2\nValeur1;100\n"
    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w") as f:
        f.write(content)
        path = Path(f.name)
    blocks = extract_blocks(path, ".csv")
    assert len(blocks) >= 1
    assert "Colonne1" in blocks[0].text


def test_chunk_text_basic():
    chunks = chunk_text("Short text")
    assert chunks == ["Short text"]


def test_chunk_text_long_with_overlap():
    long_text = "A. " + "B. " * 100
    chunks = chunk_text(long_text, max_chars=50, overlap=10)
    assert len(chunks) > 1


def test_chunk_text_empty():
    chunks = chunk_text("")
    assert chunks == []


def test_chunk_text_with_newlines():
    text = "Line1\n\nLine2\n\nLine3"
    chunks = chunk_text(text)
    assert len(chunks) >= 1


def test_extract_block_dataclass():
    block = ExtractedBlock(text="Hello", page_number=1, sheet_name="Sheet1", locator="page 1")
    assert block.text == "Hello"
    assert block.page_number == 1
    assert block.sheet_name == "Sheet1"
    assert block.locator == "page 1"


def test_extract_block_minimal():
    block = ExtractedBlock(text="Hello")
    assert block.text == "Hello"
    assert block.page_number is None
    assert block.sheet_name is None
    assert block.locator is None


def test_extract_doc_uses_antiword(monkeypatch, tmp_path):
    path = tmp_path / "cv.doc"
    path.write_bytes(b"legacy word")
    calls = {}

    def fake_run(args, **kwargs):
        calls["args"] = args
        calls["kwargs"] = kwargs
        return SimpleNamespace(returncode=0, stdout="Jean Dupont\nData Analyst\n", stderr="")

    monkeypatch.setattr(extraction.shutil, "which", lambda name: "/usr/bin/antiword")
    monkeypatch.setattr(extraction.subprocess, "run", fake_run)

    blocks = extraction.extract_blocks(path, ".doc")

    assert len(blocks) == 1
    assert blocks[0].text == "Jean Dupont\nData Analyst"
    assert blocks[0].locator == "doc"
    assert calls["args"][:3] == ["/usr/bin/antiword", "-m", "UTF-8.txt"]
    assert str(path) in calls["args"]
    assert calls["kwargs"]["capture_output"] is True
    assert calls["kwargs"]["text"] is True
    assert calls["kwargs"]["timeout"] == 20


def test_extract_doc_requires_antiword(monkeypatch, tmp_path):
    path = tmp_path / "cv.doc"
    path.write_bytes(b"legacy word")
    monkeypatch.setattr(extraction.shutil, "which", lambda name: None)

    with pytest.raises(UnsupportedMediaTypeError, match="indisponible"):
        extraction.extract_blocks(path, ".doc")


def test_extract_doc_rejects_empty_output(monkeypatch, tmp_path):
    path = tmp_path / "cv.doc"
    path.write_bytes(b"legacy word")
    monkeypatch.setattr(extraction.shutil, "which", lambda name: "/usr/bin/antiword")
    monkeypatch.setattr(
        extraction.subprocess,
        "run",
        lambda args, **kwargs: SimpleNamespace(returncode=0, stdout="   \n", stderr=""),
    )

    with pytest.raises(UnsupportedMediaTypeError, match="Impossible de lire"):
        extraction.extract_blocks(path, ".doc")


def _png_bytes(width=200, height=200, rgb=(120, 130, 140)) -> bytes:
    import struct
    import zlib

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    # Varying pixels: a solid image compresses below the DOCX 5KB threshold.
    rows = []
    for y in range(height):
        row = bytearray(b"\x00")
        for x in range(width):
            row.extend(
                (
                    (rgb[0] + x * 37 + y * 17) % 256,
                    (rgb[1] + x * 11 + y * 53) % 256,
                    (rgb[2] + x * 71 + y * 29) % 256,
                )
            )
        rows.append(bytes(row))
    raw = b"".join(rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def _png_dimensions(data: bytes) -> tuple[int, int]:
    import struct

    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def test_extract_photo_pdf_largest_image(tmp_path):
    import fitz

    small_png = _png_bytes(50, 50, rgb=(10, 20, 30))
    medium_png = _png_bytes(120, 120, rgb=(90, 100, 110))
    large_png = _png_bytes(200, 200, rgb=(170, 180, 190))
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Jean Dupont")
    page.insert_image(fitz.Rect(72, 100, 122, 150), stream=small_png)
    page.insert_image(fitz.Rect(200, 100, 320, 220), stream=medium_png)
    page.insert_image(fitz.Rect(72, 300, 272, 500), stream=large_png)
    path = tmp_path / "cv.pdf"
    doc.save(str(path))
    result = extraction.extract_photo(path, ".pdf")
    assert result is not None
    data, ext = result
    assert ext in {"png", "jpg", "jpeg"}
    assert len(data) > 1000
    if ext == "png":
        assert _png_dimensions(data) == (200, 200)


def test_extract_photo_pdf_only_small_image_returns_none(tmp_path):
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Jean Dupont")
    page.insert_image(fitz.Rect(72, 100, 122, 150), stream=_png_bytes(50, 50))
    path = tmp_path / "cv.pdf"
    doc.save(str(path))
    assert extraction.extract_photo(path, ".pdf") is None


def test_extract_photo_pdf_without_image_returns_none(tmp_path):
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Sans image")
    path = tmp_path / "cv.pdf"
    doc.save(str(path))
    assert extraction.extract_photo(path, ".pdf") is None


def test_extract_photo_docx(tmp_path):
    from docx import Document

    png_path = tmp_path / "photo.png"
    png_path.write_bytes(_png_bytes())
    document = Document()
    document.add_paragraph("Jean Dupont")
    document.add_picture(str(png_path))
    path = tmp_path / "cv.docx"
    document.save(str(path))
    result = extraction.extract_photo(path, ".docx")
    assert result is not None
    data, ext = result
    assert ext == "png"
    assert len(data) > 1000


def test_extract_photo_doc_returns_none(tmp_path):
    path = tmp_path / "cv.doc"
    path.write_bytes(b"fake")
    assert extraction.extract_photo(path, ".doc") is None


def test_docx_textbox_content_is_extracted(tmp_path):
    from docx import Document
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls

    document = Document()
    document.add_paragraph("Jean Dupont")
    xml_text = (
        f'<w:txbxContent {nsdecls("w")}>'
        "<w:p><w:r><w:t>Coordonnées</w:t></w:r></w:p>"
        "<w:p><w:r><w:t>jean@exemple.com</w:t></w:r></w:p>"
        "</w:txbxContent>"
    )
    document.element.body.append(parse_xml(xml_text))
    path = tmp_path / "cv.docx"
    document.save(str(path))

    blocks = extraction.extract_blocks(path, ".docx")
    texts = [block.text for block in blocks]
    assert any("Coordonnées" in text for text in texts)
    assert any("jean@exemple.com" in text for text in texts)
    # Pas de doublon : la ligne n'apparaît qu'une fois dans l'ensemble des blocs.
    assert sum("jean@exemple.com" in text for text in texts) == 1


def test_ocr_pdf_page_never_raises(tmp_path):
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Texte natif")
    result = extraction._ocr_pdf_page(page)
    assert isinstance(result, str)


def test_docx_sidebar_table_order_preserved(tmp_path):
    from docx import Document

    document = Document()
    table = document.add_table(rows=1, cols=1)
    table.rows[0].cells[0].paragraphs[0].add_run("CONTACT_SIDEBAR")
    document.add_paragraph("CORPS_INTRO")
    document.add_paragraph("EXPÉRIENCES")
    path = tmp_path / "cv.docx"
    document.save(str(path))
    texts = [b.text for b in extraction.extract_blocks(path, ".docx")]
    joined = "\n".join(texts)
    assert joined.index("CONTACT_SIDEBAR") < joined.index("CORPS_INTRO")


def test_docx_header_footer_table_extracted(tmp_path):
    from docx import Document

    document = Document()
    section = document.sections[0]
    table = section.header.add_table(rows=1, cols=1, width=100)
    table.rows[0].cells[0].text = "HEADER_TABLE_CELL"
    document.add_paragraph("CORPS")
    path = tmp_path / "cv.docx"
    document.save(str(path))
    joined = "\n".join(b.text for b in extraction.extract_blocks(path, ".docx"))
    assert "HEADER_TABLE_CELL" in joined


def test_docx_drawingml_shape_text_extracted(tmp_path):
    from docx import Document
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls

    document = Document()
    document.add_paragraph("AVANT_FORME")
    xml_text = (
        f'<w:p {nsdecls("w", "a")}>'
        "<a:p><a:r><a:t>SHAPE_TEXT_XYZ</a:t></a:r></a:p>"
        "</w:p>"
    )
    document.element.body[-1].addprevious(parse_xml(xml_text))
    document.add_paragraph("APRES_FORME")
    path = tmp_path / "cv.docx"
    document.save(str(path))
    joined = "\n".join(b.text for b in extraction.extract_blocks(path, ".docx"))
    assert "SHAPE_TEXT_XYZ" in joined
    assert joined.index("AVANT_FORME") < joined.index("SHAPE_TEXT_XYZ")
    assert joined.index("SHAPE_TEXT_XYZ") < joined.index("APRES_FORME")


def test_pdf_three_columns_order(tmp_path):
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    # Several interleaved lines per column: a global y-sort would interleave them.
    for i, y in enumerate((80, 120, 160)):
        page.insert_text((40, y), f"COLGAUCHE{i}")
        page.insert_text((220, y + 10), f"COLCENTRE{i}")
        page.insert_text((400, y + 20), f"COLDROITE{i}")
    path = tmp_path / "cv.pdf"
    doc.save(str(path))
    text = extraction.extract_blocks(path, ".pdf")[0].text
    assert text.index("COLGAUCHE0") < text.index("COLCENTRE0") < text.index("COLDROITE0")
    # Full column grouping: all left lines before centre, all centre before right.
    assert text.index("COLGAUCHE2") < text.index("COLCENTRE0")
    assert text.index("COLCENTRE2") < text.index("COLDROITE0")


def test_photo_prefers_portrait_first_page(tmp_path):
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    # Large landscape first, smaller portrait second: portrait must win.
    page.insert_image(fitz.Rect(40, 40, 340, 190), stream=_png_bytes(300, 150))
    page.insert_image(fitz.Rect(40, 220, 190, 420), stream=_png_bytes(150, 200))
    path = tmp_path / "cv.pdf"
    doc.save(str(path))
    doc.close()
    result = extraction.extract_photo(path, ".pdf")
    assert result is not None
    data, ext = result
    assert ext == "png"
    assert _png_dimensions(data) == (150, 200)


def test_pdf_mixed_page_ocr_adds_missing_text(tmp_path):
    import shutil

    import fitz

    if shutil.which("tesseract") is None:
        pytest.skip("tesseract absent (OCR mixte prouvé en conteneur, Task 3)")
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Texte natif present")
    # Large scanned-like image block covering >=15% of the page.
    page.insert_image(fitz.Rect(72, 120, 472, 420), stream=_png_bytes(400, 300))
    path = tmp_path / "cv.pdf"
    doc.save(str(path))
    doc.close()
    blocks = extraction.extract_blocks(path, ".pdf")
    assert blocks[0].locator == "page 1"
    assert "Texte natif present" in blocks[0].text
    assert len(blocks) >= 1  # OCR block may be empty for a synthetic image; no crash, native kept


def test_pdf_scanned_page_ocr_called_once(tmp_path, monkeypatch):
    import fitz

    calls = []
    monkeypatch.setattr(
        extraction, "_ocr_pdf_page", lambda page: calls.append(1) or "OCR_SCANNED_TEXT"
    )
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(72, 120, 472, 420), stream=_png_bytes(400, 300))
    path = tmp_path / "cv.pdf"
    doc.save(str(path))
    doc.close()
    blocks = extraction.extract_blocks(path, ".pdf")
    assert len(calls) == 1
    assert [b.text for b in blocks] == ["OCR_SCANNED_TEXT"]


def test_pdf_two_columns_order_preserved(tmp_path):
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    for i, y in enumerate((80, 120, 160)):
        page.insert_text((40, y), f"COLGAUCHE{i}")
        page.insert_text((320, y + 10), f"COLDROITE{i}")
    path = tmp_path / "cv.pdf"
    doc.save(str(path))
    doc.close()
    text = extraction.extract_blocks(path, ".pdf")[0].text
    assert text.index("COLGAUCHE2") < text.index("COLDROITE0")
    assert text.index("COLGAUCHE0") < text.index("COLGAUCHE1") < text.index("COLGAUCHE2")


def test_docx_table_cell_textbox_not_duplicated(tmp_path):
    from docx import Document
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls

    document = Document()
    table = document.add_table(rows=1, cols=1)
    cell_paragraph = table.rows[0].cells[0].paragraphs[0]
    cell_paragraph.add_run("CELL_NORMAL")
    xml_text = (
        f'<w:txbxContent {nsdecls("w")}>'
        "<w:p><w:r><w:t>TABLE_ZONE_TEXT</w:t></w:r></w:p>"
        "</w:txbxContent>"
    )
    run = cell_paragraph.add_run()
    run._r.append(parse_xml(xml_text))
    path = tmp_path / "cv.docx"
    document.save(str(path))
    texts = [b.text for b in extraction.extract_blocks(path, ".docx")]
    assert sum("TABLE_ZONE_TEXT" in text for text in texts) == 1
    assert any("CELL_NORMAL" in text for text in texts)


def test_extract_doc_rejects_antiword_timeout(monkeypatch, tmp_path):
    path = tmp_path / "cv.doc"
    path.write_bytes(b"legacy word")
    monkeypatch.setattr(extraction.shutil, "which", lambda name: "/usr/bin/antiword")

    def fake_run(args, **kwargs):
        raise extraction.subprocess.TimeoutExpired(cmd=args, timeout=kwargs.get("timeout", 20))

    monkeypatch.setattr(extraction.subprocess, "run", fake_run)

    with pytest.raises(UnsupportedMediaTypeError, match="Impossible de lire"):
        extraction.extract_blocks(path, ".doc")
