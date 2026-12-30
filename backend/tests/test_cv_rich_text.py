import io

import pymupdf
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH

from app.modules.cv.renderers import render_docx, render_pdf
from app.modules.cv.schemas import Basics, ResumeContent

KW = dict(
    template_key="classic",
    accent_color="#2563EB",
    font_family="helvetica",
    font_size=10,
    line_spacing=1.15,
    language="fr",
)


def pdf_text(data: bytes) -> str:
    doc = pymupdf.open(stream=data, filetype="pdf")
    return "\n".join(page.get_text() for page in doc)


def docx_document(data: bytes):
    return Document(io.BytesIO(data))


def rich_sample(summary: str) -> ResumeContent:
    return ResumeContent(
        basics=Basics(first_name="Camille", last_name="Martin"),
        summary=summary,
    )


def test_pdf_renders_rich_text_formatting_and_lists_without_markup():
    content = rich_sample(
        '<p data-align="center">Profil <b>gras</b> <i>italique</i> <u>souligné</u></p>'
        "<ul><li>Premier point</li><li><b>Deuxième</b> point</li></ul>"
        "<ol><li>Étape une</li></ol>"
    )
    text = pdf_text(render_pdf(content, **KW))
    expected_values = (
        "Profil gras italique souligné",
        "Premier point",
        "Deuxième point",
        "Étape une",
    )
    for expected in expected_values:
        assert expected in text
    assert "<b>" not in text
    assert "data-align" not in text


def test_docx_renders_rich_text_runs_and_alignment():
    content = rich_sample(
        '<p data-align="center">Profil <b>gras</b> <i>italique</i> <u>souligné</u></p>'
    )
    document = docx_document(render_docx(content, **KW))
    paragraph = next(p for p in document.paragraphs if p.text == "Profil gras italique souligné")
    assert paragraph.alignment == WD_ALIGN_PARAGRAPH.CENTER
    runs = {run.text: run for run in paragraph.runs}
    assert runs["gras"].bold is True
    assert runs["italique"].italic is True
    assert runs["souligné"].underline is True


def test_docx_renders_rich_lists():
    content = rich_sample(
        "<ul><li>Premier point</li><li><b>Deuxième</b> point</li></ul>"
        "<ol><li>Étape une</li></ol>"
    )
    document = docx_document(render_docx(content, **KW))
    paragraphs = {p.text: p for p in document.paragraphs}
    assert paragraphs["Premier point"].style.name == "List Bullet"
    assert paragraphs["Deuxième point"].style.name == "List Bullet"
    assert paragraphs["Deuxième point"].runs[0].bold is True
    assert paragraphs["Étape une"].style.name == "List Number"


def test_plain_text_summary_is_still_rendered_as_before():
    content = rich_sample("Ligne une\nLigne deux")
    pdf = pdf_text(render_pdf(content, **KW))
    assert "Ligne une" in pdf
    assert "Ligne deux" in pdf

    document = docx_document(render_docx(content, **KW))
    assert any("Ligne une" in p.text for p in document.paragraphs)
    assert any("Ligne deux" in p.text for p in document.paragraphs)
