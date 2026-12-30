import base64
import io

import pymupdf
from docx import Document

from app.modules.cv.renderers import render_docx, render_pdf
from app.modules.cv.schemas import (
    Basics,
    Certification,
    Education,
    Experience,
    Interest,
    Language,
    ResumeContent,
    Skill,
    ordered_section_keys,
)

KW = dict(
    template_key="classic",
    accent_color="#2563EB",
    font_family="helvetica",
    font_size=10,
    line_spacing=1.15,
    language="fr",
)

PNG_PHOTO = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAAFElEQVR4nGNUTX7NgA0wYRUdtBIAJUMBgy4eB/0AAAAASUVORK5CYII="
)


def pdf_text(data: bytes) -> str:
    doc = pymupdf.open(stream=data, filetype="pdf")
    return "\n".join(page.get_text() for page in doc)


def pdf_words(data: bytes):
    doc = pymupdf.open(stream=data, filetype="pdf")
    return [w for page in doc for w in page.get_text("words")]


def docx_paragraphs(data: bytes) -> list[str]:
    doc = Document(io.BytesIO(data))
    return [p.text for p in doc.paragraphs]


def sample(**over) -> ResumeContent:
    base = dict(
        summary="Zxsummaryunique résumé.",
        experiences=[Experience(title="DevX", company="Acme", start_date="2020-01")],
        education=[Education(degree="MasterX", school="UniX")],
        skills=[Skill(name="PythonX")],
        languages=[Language(name="AnglaisX", level="C1")],
        certifications=[Certification(name="PMPX")],
        interests=[Interest(name="VoileX")],
        qualities=["RigueurX"],
    )
    base.update(over)
    return ResumeContent(**base)


def test_renderers_omit_skill_level_when_none():
    content = sample(skills=[Skill(name="PythonX", level=None)])

    pdf = pdf_text(render_pdf(content, **KW))
    assert "PythonX" in pdf
    assert "PythonX (None/5)" not in pdf
    assert "PythonX (3/5)" not in pdf

    skill_line = next(p for p in docx_paragraphs(render_docx(content, **KW)) if "PythonX" in p)
    assert skill_line == "PythonX"


def test_unknown_section_keys_are_dropped_by_validation():
    content = ResumeContent(
        section_order=["skills", "nimporte-quoi", "skills"],
        hidden_sections=["inconnu"],
    )
    assert content.section_order == ["skills"]
    assert content.hidden_sections == []


def test_ordered_section_keys_resolution():
    assert ordered_section_keys([], []) == [
        "summary",
        "experiences",
        "education",
        "skills",
        "languages",
        "certifications",
        "interests",
        "qualities",
        "custom_sections",
    ]
    assert ordered_section_keys(["skills", "summary"], ["education"]) == [
        "skills",
        "summary",
        "experiences",
        "languages",
        "certifications",
        "interests",
        "qualities",
        "custom_sections",
    ]


def test_pdf_respects_section_order_and_hidden():
    content = sample(
        section_order=["skills", "experiences", "summary"],
        hidden_sections=["certifications"],
    )
    text = pdf_text(render_pdf(content, **KW)).upper()
    assert text.index("COMPÉTENCES") < text.index("EXPÉRIENCES") < text.index("PROFIL")
    assert "PMPX" not in text


def test_docx_respects_section_order_and_hidden():
    content = sample(
        section_order=["skills", "experiences", "summary"],
        hidden_sections=["certifications"],
    )
    paras = docx_paragraphs(render_docx(content, **KW))
    idx = {text: i for i, text in enumerate(paras)}
    assert idx["COMPÉTENCES"] < idx["EXPÉRIENCES"] < idx["PROFIL"]
    assert not any("PMPX" in p for p in paras)


def test_default_order_when_section_order_empty():
    content = sample()
    text = pdf_text(render_pdf(content, **KW)).upper()
    order = ["PROFIL", "EXPÉRIENCES", "FORMATION", "COMPÉTENCES", "LANGUES",
             "CERTIFICATIONS", "CENTRES D'INTÉRÊT", "QUALITÉS"]
    positions = [text.index(h) for h in order]
    assert positions == sorted(positions)

    paras = docx_paragraphs(render_docx(content, **KW))
    idx = {text: i for i, text in enumerate(paras)}
    positions = [idx[h] for h in order]
    assert positions == sorted(positions)


def test_pdf_and_docx_include_birth_place():
    content = sample(
        basics=Basics(
            first_name="Camille",
            last_name="Martin",
            birth_date="1990-05",
            birth_place="Lyon",
        )
    )
    pdf = pdf_text(render_pdf(content, **KW))
    assert "Né(e) le 05/1990" in pdf
    assert "Né(e) à Lyon" in pdf

    paras = docx_paragraphs(render_docx(content, **KW))
    assert "Né(e) le 05/1990 · Né(e) à Lyon" in paras

    english_pdf = pdf_text(render_pdf(content, **{**KW, "language": "en"}))
    assert "Born in Lyon" in english_pdf


def test_pdf_and_docx_include_department_and_region():
    content = sample(
        basics=Basics(
            first_name="Camille",
            last_name="Martin",
            city="Lyon",
            departement="Rhône",
            region="Auvergne-Rhône-Alpes",
            country="France",
        )
    )
    location = "Lyon, Rhône, Auvergne-Rhône-Alpes, France"
    assert location in pdf_text(render_pdf(content, **KW))
    assert any(location in para for para in docx_paragraphs(render_docx(content, **KW)))


def test_pdf_sidebar_qualities_in_side_column_and_summary_once():
    content = sample(section_order=["interests", "skills"])
    data = render_pdf(content, **{**KW, "template_key": "vertical"})
    text = pdf_text(data).upper()
    occurrences = text.count("ZXSUMMARYUNIQUE")
    assert occurrences == 1

    words = pdf_words(data)
    quality_words = [w for w in words if w[4].upper().startswith("QUALIT")]
    assert quality_words, "qualities heading missing in sidebar PDF"
    # left (sidebar) column starts near left margin (~51pt); main column >200pt
    assert quality_words[0][0] < 200

    # intra-sidebar order: interests before skills per section_order
    assert text.index("CENTRES D'INTÉRÊT") < text.index("COMPÉTENCES")


def test_pdf_sidebar_hidden_section_absent():
    content = sample(hidden_sections=["skills", "qualities"])
    text = pdf_text(render_pdf(content, **{**KW, "template_key": "vertical"})).upper()
    assert "PYTHONX" not in text
    assert "RIGUEURX" not in text
    assert "COMPÉTENCES" not in text


def test_chrono_pdf_includes_photo_at_top_right(tmp_path):
    photo = tmp_path / "photo.png"
    photo.write_bytes(PNG_PHOTO)
    content = sample(basics=Basics(first_name="Camille", last_name="Martin"))

    data = render_pdf(content, **{**KW, "template_key": "chrono", "photo_path": photo})
    page = pymupdf.open(stream=data, filetype="pdf")[0]
    images = page.get_image_info()

    assert images
    bbox = images[0]["bbox"]
    assert bbox[0] > page.rect.width / 2
    assert bbox[1] < page.rect.height / 3


def test_chrono_docx_places_photo_in_right_header_cell(tmp_path):
    photo = tmp_path / "photo.png"
    photo.write_bytes(PNG_PHOTO)
    content = sample(
        basics=Basics(
            first_name="Camille",
            last_name="Martin",
            email="camille@example.com",
        )
    )

    data = render_docx(content, **{**KW, "template_key": "chrono", "photo_path": photo})
    document = Document(io.BytesIO(data))

    assert document.tables
    left, right = document.tables[0].rows[0].cells
    assert "Camille Martin" in left.text
    assert "camille@example.com" in left.text
    assert right._tc.xpath(".//w:drawing")
    assert len(document.inline_shapes) == 1


def test_docx_omits_photo_when_template_does_not_support_it(tmp_path):
    photo = tmp_path / "photo.png"
    photo.write_bytes(PNG_PHOTO)

    data = render_docx(
        sample(),
        **{**KW, "template_key": "simple", "photo_path": photo},
    )
    document = Document(io.BytesIO(data))

    assert not document.inline_shapes
