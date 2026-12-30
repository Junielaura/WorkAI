import copy
import io
import re
from collections.abc import Callable
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document as DocxDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    HRFlowable,
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.modules.cv.rich_text import (
    RichTextParagraph,
    parse_rich_text,
    rich_text_to_reportlab_markup,
)
from app.modules.cv.schemas import ResumeContent, Skill, ordered_section_keys

TEMPLATES: dict[str, dict[str, object]] = {
    "classic": {
        "name": "Classique",
        "description": "Mise en page sobre en une colonne, lisible et compatible ATS.",
        "family": "classic",
        "default_accent": "#2563EB",
        "default_font": "helvetica",
        "supports_photo": True,
        "circular_photo": False,
    },
    "professional": {
        "name": "Professionnel",
        "description": "Modèle de CV évocateur de tradition et de précision.",
        "family": "classic",
        "default_accent": "#1E3A8A",
        "default_font": "georgia",
        "supports_photo": True,
        "circular_photo": False,
    },
    "simple": {
        "name": "Simple",
        "description": "Épuré, sans photo par défaut, centré sur le contenu.",
        "family": "classic",
        "default_accent": "#374151",
        "default_font": "helvetica",
        "supports_photo": False,
        "circular_photo": False,
    },
    "elegant": {
        "name": "Élégante",
        "description": "Un modèle de CV contemporain fait de contrastes et de lignes marquées.",
        "family": "classic",
        "default_accent": "#7C2D12",
        "default_font": "georgia",
        "supports_photo": True,
        "circular_photo": False,
    },
    "luxe": {
        "name": "Luxe",
        "description": (
            "Sobriété et élégance sont les maîtres mots de ce modèle de CV "
            "à la mise en page raffinée."
        ),
        "family": "classic",
        "default_accent": "#111827",
        "default_font": "georgia",
        "supports_photo": True,
        "circular_photo": False,
    },
    "vertical": {
        "name": "Vertical",
        "description": "Barre latérale avec photo et coordonnées.",
        "family": "sidebar",
        "default_accent": "#0F766E",
        "default_font": "helvetica",
        "supports_photo": True,
        "circular_photo": False,
    },
    "circular": {
        "name": "Circulaire",
        "description": "Photo encadrée d'un cercle dans la barre latérale.",
        "family": "sidebar",
        "default_accent": "#7C3AED",
        "default_font": "helvetica",
        "supports_photo": True,
        "circular_photo": True,
    },
    "metro": {
        "name": "Metro",
        "description": (
            "Les blocs de couleur mêlent graphisme franc et sobriété dans ce modèle de CV créatif."
        ),
        "family": "sidebar",
        "default_accent": "#EA580C",
        "default_font": "helvetica",
        "supports_photo": True,
        "circular_photo": False,
    },
    "horizontal": {
        "name": "Horizontal",
        "description": "Mise en page épurée avec une en-tête horizontale.",
        "family": "banner",
        "default_accent": "#2563EB",
        "default_font": "calibri",
        "supports_photo": True,
        "circular_photo": False,
    },
    "modern": {
        "name": "Moderne",
        "description": (
            "Un modèle de CV accrocheur pour souligner votre candidature au moyen de la couleur."
        ),
        "family": "banner",
        "default_accent": "#0F766E",
        "default_font": "helvetica",
        "supports_photo": True,
        "circular_photo": False,
    },
    "informel": {
        "name": "Informel",
        "description": "Un modèle de CV moderne avec couleur franche et audace.",
        "family": "banner",
        "default_accent": "#DB2777",
        "default_font": "helvetica",
        "supports_photo": True,
        "circular_photo": False,
    },
    "chrono": {
        "name": "Chrono",
        "description": (
            "Un design moderne empreint de dynamisme centré sur les étapes de votre carrière."
        ),
        "family": "timeline",
        "default_accent": "#2563EB",
        "default_font": "calibri",
        "supports_photo": True,
        "circular_photo": False,
    },
}

TEMPLATE_KEY_MAP = {"minimal": "simple"}


def template_family(template_key: str) -> str:
    key = TEMPLATE_KEY_MAP.get(template_key, template_key)
    return str(TEMPLATES.get(key, TEMPLATES["classic"]).get("family", "classic"))


PDF_FONTS: dict[str, tuple[str, str]] = {
    "helvetica": ("Helvetica", "Helvetica-Bold"),
    "georgia": ("Times-Roman", "Times-Bold"),
    "calibri": ("Helvetica", "Helvetica-Bold"),
}

DOCX_FONTS: dict[str, str] = {
    "helvetica": "Calibri",
    "georgia": "Georgia",
    "calibri": "Calibri",
}

_GRAY = colors.HexColor("#4B5563")

SECTION_LABELS: dict[str, dict[str, str]] = {
    "fr": {
        "profile": "Profil",
        "contact": "Coordonnées",
        "experiences": "Expériences",
        "education": "Formation",
        "skills": "Compétences",
        "languages": "Langues",
        "certifications": "Certifications",
        "interests": "Centres d'intérêt",
        "qualities": "Qualités",
        "section": "Section",
        "born": "Né(e) le",
        "born_place": "Né(e) à",
        "driving": "Permis",
    },
    "en": {
        "profile": "Profile",
        "contact": "Contact",
        "experiences": "Experience",
        "education": "Education",
        "skills": "Skills",
        "languages": "Languages",
        "certifications": "Certifications",
        "interests": "Interests",
        "qualities": "Strengths",
        "section": "Section",
        "born": "Born",
        "born_place": "Born in",
        "driving": "Driving licence",
    },
}


def _labels(language: str) -> dict[str, str]:
    return SECTION_LABELS.get(language, SECTION_LABELS["fr"])


def _fmt_date(value: str | None) -> str:
    if not value:
        return ""
    if "-" in value:
        parts = value.split("-")
        if len(parts) == 3:
            return f"{parts[2]}/{parts[1]}/{parts[0]}"
        return f"{parts[1]}/{parts[0]}"
    return value


def _period(start: str | None, end: str | None, current: bool, language: str) -> str:
    left = _fmt_date(start)
    if current:
        right = "Aujourd'hui" if language == "fr" else "Present"
    else:
        right = _fmt_date(end)
    if left and right:
        return f"{left} – {right}"
    return left or right


def _full_name(content: ResumeContent) -> str:
    parts = [content.basics.first_name.strip(), content.basics.last_name.strip()]
    name = " ".join(part for part in parts if part)
    return name or "Curriculum Vitae"


def _contact_items(content: ResumeContent) -> list[str]:
    basics = content.basics
    address = basics.address.strip()
    city = basics.city.strip()
    departement = basics.departement.strip()
    region = basics.region.strip()
    country = basics.country.strip()
    parts = [address, city, departement, region, country]
    if address:
        parts = [
            part
            for index, part in enumerate(parts)
            if part and (index == 0 or part.lower() not in address.lower())
        ]
    location = ", ".join(part for part in parts if part)
    return [
        value
        for value in (
            basics.email.strip(),
            basics.phone.strip(),
            location,
            basics.linkedin_url.strip(),
            basics.website.strip(),
        )
        if value
    ]


def _personal_items(content: ResumeContent, language: str) -> list[str]:
    basics = content.basics
    labels = _labels(language)
    birth = ""
    if basics.birth_date:
        birth = f"{labels['born']} {_fmt_date(basics.birth_date)}"
    birth_place = (
        f"{labels['born_place']} {basics.birth_place.strip()}"
        if basics.birth_place.strip()
        else ""
    )
    driving = (
        f"{labels['driving']} {basics.driving_license.strip()}"
        if basics.driving_license.strip()
        else ""
    )
    return [
        value
        for value in (
            birth,
            birth_place,
            basics.nationality.strip(),
            basics.marital_status.strip(),
            driving,
        )
        if value
    ]


def _supports_photo(template_key: str) -> bool:
    key = TEMPLATE_KEY_MAP.get(template_key, template_key)
    return bool(TEMPLATES.get(key, TEMPLATES["classic"]).get("supports_photo"))


def _skill_label(skill: Skill) -> str:
    label = f"{skill.category} : {skill.name}" if skill.category.strip() else skill.name
    if skill.level is not None:
        label += f" ({skill.level}/5)"
    return label


def _photo_flowable(photo_path: Path | None, size: float, circular: bool = False) -> Image | None:
    if photo_path is None or not photo_path.exists():
        return None
    try:
        width, height = ImageReader(str(photo_path)).getSize()
    except Exception:  # noqa: BLE001 - unreadable photo is skipped
        return None
    if not width or not height:
        return None
    ratio = min(size / width, size / height)
    img = Image(str(photo_path), width=width * ratio, height=height * ratio)
    if circular:
        try:
            from reportlab.graphics import renderPDF
            from reportlab.graphics.shapes import Circle, Drawing, Rect
            # Create a clipping path: circle in the center of the image
            d = Drawing(width, height)
            circle = Circle(width / 2, height / 2, min(width, height) / 2)
            circle.strokeColor = None
            circle.fillColor = None
            d.add(circle)
            # Add a rectangular background
            r = Rect(0, 0, width, height)
            r.fillColor = colors.white
            d.add(r)
            # Add the image inside the clipping path
            # Use the image's file path for proper rendering
            d.add(Image(str(photo_path), width=width, height=height))
            # Render with clipping to circular path
            result = renderPDF.drawToString(d)
            # Create a new Image from the clipped result
            clipped_img = ImageReader(io.BytesIO(result))
            cw, ch = clipped_img.getSize()
            if cw and ch:
                return Image(io.BytesIO(result), width=cw, height=ch)
        except Exception:  # noqa: BLE001 - fallback to regular image
            pass
    return img


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------


def _pdf_styles(
    accent: colors.Color,
    regular: str,
    bold: str,
    font_size: float = 10,
    line_spacing: float = 1.15,
) -> dict[str, ParagraphStyle]:
    def scaled(ratio: float) -> tuple[float, float]:
        size = font_size * ratio
        return size, size * line_spacing

    name_size, name_leading = scaled(2.0)
    headline_size, headline_leading = scaled(1.1)
    contact_size, contact_leading = scaled(0.85)
    heading_size, heading_leading = scaled(1.1)
    body_size, body_leading = scaled(0.95)
    small_size, small_leading = scaled(0.85)
    entry_size, entry_leading = scaled(1.0)
    return {
        "name": ParagraphStyle(
            "cv-name", fontName=bold, fontSize=name_size, leading=name_leading, textColor=accent
        ),
        "headline": ParagraphStyle(
            "cv-headline",
            fontName=regular,
            fontSize=headline_size,
            leading=headline_leading,
            textColor=_GRAY,
        ),
        "contact": ParagraphStyle(
            "cv-contact",
            fontName=regular,
            fontSize=contact_size,
            leading=contact_leading,
            textColor=_GRAY,
        ),
        "heading": ParagraphStyle(
            "cv-heading",
            fontName=bold,
            fontSize=heading_size,
            leading=heading_leading,
            textColor=accent,
            spaceBefore=4,
            spaceAfter=1,
        ),
        "body": ParagraphStyle(
            "cv-body", fontName=regular, fontSize=body_size, leading=body_leading
        ),
        "small": ParagraphStyle(
            "cv-small",
            fontName=regular,
            fontSize=small_size,
            leading=small_leading,
            textColor=_GRAY,
        ),
        "entry": ParagraphStyle(
            "cv-entry", fontName=regular, fontSize=entry_size, leading=entry_leading
        ),
    }


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(text).replace("\n", "<br/>"), style)


_PDF_ALIGNMENTS = {
    "left": TA_LEFT,
    "center": TA_CENTER,
    "right": TA_RIGHT,
    "justify": TA_JUSTIFY,
}


def _pdf_rich_style(style: ParagraphStyle, alignment: str) -> ParagraphStyle:
    if alignment == "left":
        return style
    copied = copy.copy(style)
    copied.alignment = _PDF_ALIGNMENTS.get(alignment, TA_LEFT)
    return copied


def _pdf_rich(value: str, style: ParagraphStyle) -> list:
    items: list = []
    for block in parse_rich_text(value):
        if isinstance(block, RichTextParagraph):
            markup = rich_text_to_reportlab_markup(block.runs)
            items.append(Paragraph(markup or " ", _pdf_rich_style(style, block.alignment)))
            continue
        for index, item in enumerate(block.items, start=1):
            marker = f"{index}. " if block.ordered else "• "
            markup = marker + rich_text_to_reportlab_markup(item.runs)
            items.append(Paragraph(markup, _pdf_rich_style(style, item.alignment)))
    return items


def _pdf_heading(title: str, styles: dict[str, ParagraphStyle], accent: colors.Color) -> list:
    return [
        Spacer(1, 6),
        Paragraph(escape(title.upper()), styles["heading"]),
        HRFlowable(width="100%", thickness=0.7, color=accent, spaceBefore=1, spaceAfter=5),
    ]


def _pdf_experiences(
    content: ResumeContent, styles: dict[str, ParagraphStyle], language: str
) -> list:
    items: list = []
    for entry in content.experiences:
        line = f"<b>{escape(entry.title)}</b>"
        if entry.company:
            line += f" — {escape(entry.company)}"
        items.append(Paragraph(line, styles["entry"]))
        meta = " · ".join(
            value
            for value in (
                entry.location.strip(),
                _period(entry.start_date, entry.end_date, entry.current, language),
            )
            if value
        )
        if meta:
            items.append(_p(meta, styles["small"]))
        if entry.description:
            items.extend(_pdf_rich(entry.description, styles["body"]))
        for achievement in entry.achievements:
            if achievement.strip():
                items.append(Paragraph(f"• {escape(achievement)}", styles["body"]))
        items.append(Spacer(1, 5))
    return items


# Zone assignment for sidebar-family PDF templates (mirrors frontend preview):
# MAIN column = summary/exp/edu/cert/custom; SIDE column = skills/lang/interests/qualities.
MAIN_ZONE = ("summary", "experiences", "education", "certifications", "custom_sections")
SIDE_ZONE = ("skills", "languages", "interests", "qualities")


def _pdf_section_builders(
    content: ResumeContent,
    styles: dict[str, ParagraphStyle],
    accent: colors.Color,
    labels: dict[str, str],
    language: str,
) -> dict[str, Callable[[], list]]:
    def summary() -> list:
        if not content.summary.strip():
            return []
        return [
            *_pdf_heading(labels["profile"], styles, accent),
            *_pdf_rich(content.summary, styles["body"]),
        ]

    def experiences() -> list:
        if not content.experiences:
            return []
        return [
            *_pdf_heading(labels["experiences"], styles, accent),
            *_pdf_experiences(content, styles, language),
        ]

    def education() -> list:
        if not content.education:
            return []
        items = _pdf_heading(labels["education"], styles, accent)
        for entry in content.education:
            line = f"<b>{escape(entry.degree)}</b>"
            if entry.school:
                line += f" — {escape(entry.school)}"
            items.append(Paragraph(line, styles["entry"]))
            meta = " · ".join(
                value
                for value in (
                    entry.location.strip(),
                    _period(entry.start_date, entry.end_date, entry.current, language),
                )
                if value
            )
            if meta:
                items.append(_p(meta, styles["small"]))
            if entry.description:
                items.extend(_pdf_rich(entry.description, styles["body"]))
            items.append(Spacer(1, 4))
        return items

    def skills() -> list:
        if not content.skills:
            return []
        return [
            *_pdf_heading(labels["skills"], styles, accent),
            _p(
                " · ".join(_skill_label(skill) for skill in content.skills if skill.name),
                styles["body"],
            ),
        ]

    def languages() -> list:
        if not content.languages:
            return []
        return [
            *_pdf_heading(labels["languages"], styles, accent),
            _p(
                " · ".join(
                    f"{language_item.name} ({language_item.level})"
                    if language_item.level
                    else language_item.name
                    for language_item in content.languages
                    if language_item.name
                ),
                styles["body"],
            ),
        ]

    def certifications() -> list:
        if not content.certifications:
            return []
        items = _pdf_heading(labels["certifications"], styles, accent)
        for certification in content.certifications:
            meta = " · ".join(
                value
                for value in (
                    certification.issuer.strip(),
                    _fmt_date(certification.date),
                    certification.url.strip(),
                )
                if value
            )
            line = f"<b>{escape(certification.name)}</b>"
            if meta:
                line += f" — {escape(meta)}"
            items.append(Paragraph(line, styles["body"]))
        return items

    def interests() -> list:
        if not content.interests:
            return []
        return [
            *_pdf_heading(labels["interests"], styles, accent),
            _p(
                ", ".join(interest.name for interest in content.interests if interest.name),
                styles["body"],
            ),
        ]

    def qualities() -> list:
        if not content.qualities:
            return []
        return [
            *_pdf_heading(labels["qualities"], styles, accent),
            _p(" · ".join(q for q in content.qualities if q.strip()), styles["body"]),
        ]

    def custom_sections() -> list:
        items: list = []
        for section in content.custom_sections:
            if not section.title.strip() and not section.items:
                continue
            items.extend(_pdf_heading(section.title or labels["section"], styles, accent))
            for item in section.items:
                line = f"<b>{escape(item.title)}</b>"
                if item.subtitle:
                    line += f" — {escape(item.subtitle)}"
                if item.date:
                    line += f" · {escape(item.date)}"
                items.append(Paragraph(line, styles["body"]))
                if item.description:
                    items.extend(_pdf_rich(item.description, styles["body"]))
                items.append(Spacer(1, 3))
        return items

    return {
        "summary": summary,
        "experiences": experiences,
        "education": education,
        "skills": skills,
        "languages": languages,
        "certifications": certifications,
        "interests": interests,
        "qualities": qualities,
        "custom_sections": custom_sections,
    }


def _timeline_markers(
    content: ResumeContent,
    styles: dict[str, object],
    accent: colors.Color,
    language: str,
) -> list:
    """Create timeline markers for experiences and education entries."""
    markers: list = []

    # Timeline marker: a small colored rectangle placed before each entry
    marker_size = 6 * mm
    marker_color = accent

    # experiences markers - just markers (entry text from section builder)
    exp_ordered_keys = ordered_section_keys(content.section_order, content.hidden_sections)
    if "experiences" in exp_ordered_keys and content.experiences:
        for _experience in content.experiences:
            # Create a marker table (colored rectangle) placed before the entry
            marker = Table([[""]], colWidths=[marker_size], rowHeights=[marker_size])
            marker.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), marker_color),
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 0),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ]
                )
            )
            markers.append(marker)
            # No entry text - section builder provides it

    # education markers - just markers (entry text from section builder)
    edu_ordered_keys = ordered_section_keys(content.section_order, content.hidden_sections)
    if "education" in edu_ordered_keys and content.education:
        for _education in content.education:
            # Create a marker table (colored rectangle) placed before the entry
            marker = Table([[""]], colWidths=[marker_size], rowHeights=[marker_size])
            marker.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), marker_color),
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 0),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ]
                )
            )
            markers.append(marker)
            # No entry text - section builder provides it

    return markers


def render_pdf(
    content: ResumeContent,
    *,
    template_key: str,
    accent_color: str,
    font_family: str,
    font_size: int = 10,
    line_spacing: float = 1.15,
    language: str = "fr",
    photo_path: Path | None = None,
) -> bytes:
    regular, bold = PDF_FONTS.get(font_family, PDF_FONTS["helvetica"])
    accent = colors.HexColor(accent_color)
    styles = _pdf_styles(accent, regular, bold, font_size, line_spacing)
    family = template_family(template_key)
    labels = _labels(language)
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=_full_name(content),
    )

    header_parts: list = [_p(_full_name(content), styles["name"])]
    if content.basics.headline:
        header_parts.append(_p(content.basics.headline, styles["headline"]))
    contacts = _contact_items(content)
    if contacts and family != "sidebar":
        header_parts.append(_p(" · ".join(contacts), styles["contact"]))
    personal = _personal_items(content, language)
    if personal and family != "sidebar":
        header_parts.append(_p(" · ".join(personal), styles["small"]))

    photo = None
    if family != "sidebar":
        photo = _photo_flowable(photo_path, 30 * mm) if _supports_photo(template_key) else None
    story: list = []

    # Banner family: add accent-colored header band behind white text
    if family == "banner":
        banner_bg = Table([["" for _ in range(2)]], colWidths=[140 * mm, 34 * mm])
        banner_bg.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), accent),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(banner_bg)

    if photo is not None:
        header = Table([[header_parts, photo]], colWidths=[140 * mm, 34 * mm])
        header.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        story.append(header)
    else:
        story.extend(header_parts)

    story.append(Spacer(1, 4))
    story.append(HRFlowable(width="100%", thickness=1.2, color=accent, spaceAfter=4))

    builders = _pdf_section_builders(content, styles, accent, labels, language)
    ordered_keys = ordered_section_keys(content.section_order, content.hidden_sections)
    if family == "sidebar":
        main_keys = [key for key in ordered_keys if key in MAIN_ZONE]
        side_keys = [key for key in ordered_keys if key in SIDE_ZONE]
    else:
        main_keys = ordered_keys
        side_keys = []
    for _key in main_keys:
        story.extend(builders[_key]())

    # Add timeline markers for experiences and education (integrated with sections)
    if family == "timeline":
        markers = _timeline_markers(content, styles, accent, language)
        story.extend(markers)

    if family == "sidebar":
        left: list = []
        _circular = template_key == "circular"
        _ph = (
            _photo_flowable(photo_path, 34 * mm, circular=_circular)
            if _supports_photo(template_key)
            else None
        )
        if _ph is not None:
            left.append(_ph)
            left.append(Spacer(1, 4))
        if contacts:
            left.extend(_pdf_heading(_labels(language)["contact"], styles, accent))
            for _c in contacts:
                left.append(_p(_c, styles["contact"]))
        if personal:
            left.extend(_pdf_heading(_labels(language)["profile"], styles, accent))
            for _c in personal:
                left.append(_p(_c, styles["small"]))
        for _key in side_keys:
            left.extend(builders[_key]())
        _bg = colors.Color(accent.red, accent.green, accent.blue, alpha=0.07)
        _t = Table([[left, story]], colWidths=[58 * mm, 116 * mm])
        _t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, 0), _bg),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (0, 0), 8),
                    ("RIGHTPADDING", (1, 0), (1, 0), 0),
                    ("LEFTPADDING", (1, 0), (1, 0), 10),
                ]
            )
        )
        story = [_t]

    document.build(story)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# DOCX
# ---------------------------------------------------------------------------


def _docx_accent(accent_color: str) -> RGBColor:
    try:
        return RGBColor.from_string(accent_color.lstrip("#"))
    except ValueError:
        return RGBColor.from_string("2563EB")


def _docx_heading(document, title: str, accent: RGBColor, font: str, font_size: int = 10) -> None:
    document.add_paragraph()
    paragraph = document.add_paragraph()
    run = paragraph.add_run(title.upper())
    run.bold = True
    run.font.size = Pt(font_size + 2)
    run.font.color.rgb = accent
    run.font.name = font


def _docx_meta(document, text: str, font: str, font_size: int = 10) -> None:
    paragraph = document.add_paragraph()
    run = paragraph.add_run(text)
    run.italic = True
    run.font.size = Pt(max(font_size - 1, 6))
    run.font.name = font
    run.font.color.rgb = RGBColor.from_string("4B5563")



_DOCX_ALIGNMENTS = {
    "left": WD_ALIGN_PARAGRAPH.LEFT,
    "center": WD_ALIGN_PARAGRAPH.CENTER,
    "right": WD_ALIGN_PARAGRAPH.RIGHT,
    "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
}


def _docx_rich_paragraph(
    document,
    runs,
    *,
    font: str,
    font_size: int,
    alignment: str = "left",
    style: str | None = None,
):
    paragraph = document.add_paragraph(style=style)
    paragraph.alignment = _DOCX_ALIGNMENTS.get(alignment, WD_ALIGN_PARAGRAPH.LEFT)
    for run in runs:
        segments = run.text.split("\n")
        last_run = None
        for index, segment in enumerate(segments):
            if segment:
                docx_run = paragraph.add_run(segment)
                docx_run.bold = run.bold
                docx_run.italic = run.italic
                docx_run.underline = run.underline
                docx_run.font.name = font
                docx_run.font.size = Pt(font_size)
                last_run = docx_run
            if index < len(segments) - 1:
                if last_run is not None:
                    last_run.add_break()
                else:
                    paragraph.add_run().add_break()
    return paragraph


def _docx_rich(document, value: str, font: str, font_size: int) -> None:
    for block in parse_rich_text(value):
        if isinstance(block, RichTextParagraph):
            _docx_rich_paragraph(
                document,
                block.runs,
                font=font,
                font_size=font_size,
                alignment=block.alignment,
            )
            continue
        list_style = "List Number" if block.ordered else "List Bullet"
        for item in block.items:
            _docx_rich_paragraph(
                document,
                item.runs,
                font=font,
                font_size=font_size,
                alignment=item.alignment,
                style=list_style,
            )


def _docx_section_builders(document, content, labels, accent, font, font_size, language):
    def summary() -> None:
        if not content.summary.strip():
            return
        _docx_heading(document, labels["profile"], accent, font, font_size)
        _docx_rich(document, content.summary, font, font_size)

    def experiences() -> None:
        if not content.experiences:
            return
        _docx_heading(document, labels["experiences"], accent, font, font_size)
        for experience in content.experiences:
            paragraph = document.add_paragraph()
            run = paragraph.add_run(experience.title)
            run.bold = True
            run.font.name = font
            if experience.company:
                paragraph.add_run(f" \u2014 {experience.company}").font.name = font
            meta = " \u00b7 ".join(
                value
                for value in (
                    experience.location.strip(),
                    _period(
                        experience.start_date,
                        experience.end_date,
                        experience.current,
                        language,
                    ),
                )
                if value
            )
            if meta:
                _docx_meta(document, meta, font, font_size)
            if experience.description:
                _docx_rich(document, experience.description, font, font_size)
            for achievement in experience.achievements:
                if achievement.strip():
                    bullet = document.add_paragraph(achievement, style="List Bullet")
                    for run in bullet.runs:
                        run.font.name = font

    def education() -> None:
        if not content.education:
            return
        _docx_heading(document, labels["education"], accent, font, font_size)
        for education_item in content.education:
            paragraph = document.add_paragraph()
            run = paragraph.add_run(education_item.degree)
            run.bold = True
            run.font.name = font
            if education_item.school:
                paragraph.add_run(f" \u2014 {education_item.school}").font.name = font
            meta = " \u00b7 ".join(
                value
                for value in (
                    education_item.location.strip(),
                    _period(
                        education_item.start_date,
                        education_item.end_date,
                        education_item.current,
                        language,
                    ),
                )
                if value
            )
            if meta:
                _docx_meta(document, meta, font, font_size)
            if education_item.description:
                _docx_rich(document, education_item.description, font, font_size)

    def skills() -> None:
        if not content.skills:
            return
        _docx_heading(document, labels["skills"], accent, font, font_size)
        document.add_paragraph(
            " \u00b7 ".join(_skill_label(skill) for skill in content.skills if skill.name)
        )

    def languages() -> None:
        if not content.languages:
            return
        _docx_heading(document, labels["languages"], accent, font, font_size)
        document.add_paragraph(
            " \u00b7 ".join(
                (
                    f"{language_item.name} ({language_item.level})"
                    if language_item.level
                    else language_item.name
                )
                for language_item in content.languages
                if language_item.name
            )
        )

    def certifications() -> None:
        if not content.certifications:
            return
        _docx_heading(document, labels["certifications"], accent, font, font_size)
        for certification in content.certifications:
            meta = " \u00b7 ".join(
                value
                for value in (
                    certification.issuer.strip(),
                    _fmt_date(certification.date),
                    certification.url.strip(),
                )
                if value
            )
            text = certification.name + (f" \u2014 {meta}" if meta else "")
            document.add_paragraph(text)

    def interests() -> None:
        if not content.interests:
            return
        _docx_heading(document, labels["interests"], accent, font, font_size)
        document.add_paragraph(
            ", ".join(interest.name for interest in content.interests if interest.name)
        )

    def qualities() -> None:
        if not content.qualities:
            return
        _docx_heading(document, labels["qualities"], accent, font, font_size)
        document.add_paragraph(" \u00b7 ".join(q for q in content.qualities if q.strip()))

    def custom_sections() -> None:
        for custom_section in content.custom_sections:
            if not custom_section.title.strip() and not custom_section.items:
                continue
            _docx_heading(
                document, custom_section.title or labels["section"], accent, font, font_size
            )
            for item in custom_section.items:
                text = item.title
                if item.subtitle:
                    text += f" \u2014 {item.subtitle}"
                if item.date:
                    text += f" \u00b7 {item.date}"
                document.add_paragraph(text)
                if item.description:
                    _docx_rich(document, item.description, font, font_size)

    return {
        "summary": summary,
        "experiences": experiences,
        "education": education,
        "skills": skills,
        "languages": languages,
        "certifications": certifications,
        "interests": interests,
        "qualities": qualities,
        "custom_sections": custom_sections,
    }


def _docx_timeline_header(
    document,
    content: ResumeContent,
    *,
    accent: RGBColor,
    font: str,
    font_size: int,
    language: str,
    photo_path: Path | None,
) -> None:
    table = document.add_table(rows=1, cols=2)
    table.autofit = False
    left, right = table.rows[0].cells
    left.width = Inches(5.55)
    right.width = Inches(1.25)

    name_paragraph = left.paragraphs[0]
    name_run = name_paragraph.add_run(_full_name(content))
    name_run.bold = True
    name_run.font.size = Pt(font_size * 2)
    name_run.font.name = font
    name_run.font.color.rgb = accent

    if content.basics.headline:
        headline = left.add_paragraph()
        run = headline.add_run(content.basics.headline)
        run.font.size = Pt(font_size + 1)
        run.font.name = font
        run.font.color.rgb = accent

    contacts = _contact_items(content)
    if contacts:
        contact = left.add_paragraph()
        run = contact.add_run(" · ".join(contacts))
        run.font.size = Pt(max(font_size - 1, 6))
        run.font.name = font
        run.font.color.rgb = RGBColor.from_string("4B5563")

    personal = _personal_items(content, language)
    if personal:
        details = left.add_paragraph()
        run = details.add_run(" · ".join(personal))
        run.font.size = Pt(max(font_size - 1, 6))
        run.font.name = font
        run.font.color.rgb = RGBColor.from_string("4B5563")

    if photo_path is not None and photo_path.exists():
        paragraph = right.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        try:
            paragraph.add_run().add_picture(str(photo_path), width=Inches(1.1))
        except Exception:  # noqa: BLE001 - unreadable photo is skipped
            pass


def render_docx(
    content: ResumeContent,
    *,
    template_key: str,
    accent_color: str,
    font_family: str,
    font_size: int = 10,
    line_spacing: float = 1.15,
    language: str = "fr",
    photo_path: Path | None = None,
) -> bytes:
    font = DOCX_FONTS.get(font_family, "Calibri")
    accent = _docx_accent(accent_color)
    labels = _labels(language)
    family = template_family(template_key)
    document = DocxDocument()

    normal = document.styles["Normal"]
    normal.font.name = font
    normal.font.size = Pt(font_size)
    normal.paragraph_format.line_spacing = line_spacing
    for docx_section in document.sections:
        docx_section.left_margin = Inches(0.7)
        docx_section.right_margin = Inches(0.7)
        docx_section.top_margin = Inches(0.6)
        docx_section.bottom_margin = Inches(0.6)

    # Template-specific: photo handling and header layout
    supports_photo = _supports_photo(template_key)
    if family == "timeline":
        _docx_timeline_header(
            document,
            content,
            accent=accent,
            font=font,
            font_size=font_size,
            language=language,
            photo_path=photo_path if supports_photo else None,
        )
    else:
        if supports_photo and photo_path is not None and photo_path.exists():
            try:
                document.add_picture(str(photo_path), width=Inches(1.1))
            except Exception:  # noqa: BLE001 - unreadable photo is skipped
                pass

        # Template-specific: name color and styling
        if family in ("banner",):
            # Banner templates: bold name with accent color
            name_paragraph = document.add_paragraph()
            name_run = name_paragraph.add_run(_full_name(content))
            name_run.bold = True
            name_run.font.size = Pt(font_size * 2)
            name_run.font.name = font
            name_run.font.color.rgb = accent
        else:
            # Other templates: standard name styling
            name_paragraph = document.add_paragraph()
            name_run = name_paragraph.add_run(_full_name(content))
            name_run.bold = True
            name_run.font.size = Pt(font_size * 2)
            name_run.font.name = font
            name_run.font.color.rgb = accent

        # Template-specific: headline styling
        if content.basics.headline:
            if family in ("banner", "timeline"):
                # Banner/timeline templates: colored headline
                headline = document.add_paragraph()
                run = headline.add_run(content.basics.headline)
                run.font.size = Pt(font_size + 1)
                run.font.name = font
                run.font.color.rgb = accent
            else:
                # Other templates: gray headline
                headline = document.add_paragraph()
                run = headline.add_run(content.basics.headline)
                run.font.size = Pt(font_size + 1)
                run.font.name = font
                run.font.color.rgb = RGBColor.from_string("4B5563")

        # Template-specific: contacts and personal info visibility
        contacts = _contact_items(content)
        if contacts and family not in ("sidebar", "timeline"):
            contact = document.add_paragraph()
            run = contact.add_run(" · ".join(contacts))
            run.font.size = Pt(max(font_size - 1, 6))
            run.font.name = font
            run.font.color.rgb = RGBColor.from_string("4B5563")

        personal = _personal_items(content, language)
        if personal and family not in ("sidebar", "timeline"):
            details = document.add_paragraph()
            run = details.add_run(" · ".join(personal))
            run.font.size = Pt(max(font_size - 1, 6))
            run.font.name = font
            run.font.color.rgb = RGBColor.from_string("4B5563")

    builders = _docx_section_builders(document, content, labels, accent, font, font_size, language)
    for _key in ordered_section_keys(content.section_order, content.hidden_sections):
        builders[_key]()

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Cover letters
# ---------------------------------------------------------------------------

_FR_MONTHS = (
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
)
_LETTER_TEXT: dict[str, dict[str, str]] = {
    "fr": {
        "subject": "Objet : Candidature au poste de {job_title}",
        "politeness": (
            "Veuillez agréer, Madame, Monsieur, "
            "l'expression de mes salutations distinguées."
        ),
    },
    "en": {
        "subject": "Subject: Application for the {job_title} position",
        "politeness": "Yours faithfully,",
    },
}


def _letter_text(language: str) -> dict[str, str]:
    return _LETTER_TEXT.get(language, _LETTER_TEXT["fr"])


def _letter_field(basics, key: str) -> str:
    if basics is None:
        return ""
    value = basics.get(key, "") if isinstance(basics, dict) else getattr(basics, key, "")
    return str(value or "").strip()


def _sender_block(basics) -> tuple[str, list[str]]:
    """(sender name, extra sender lines) — empty parts omitted cleanly."""
    first = _letter_field(basics, "first_name")
    last = _letter_field(basics, "last_name")
    name = " ".join(part for part in (first, last) if part)
    address = _letter_field(basics, "address")
    city = _letter_field(basics, "city")
    country = _letter_field(basics, "country")
    location_parts = [
        part
        for index, part in enumerate((address, city, country))
        if part and (index == 0 or part.lower() not in address.lower())
    ]
    location = ", ".join(location_parts)
    contact = " · ".join(
        part
        for part in (_letter_field(basics, "email"), _letter_field(basics, "phone"))
        if part
    )
    lines = [part for part in (location, contact) if part]
    return name, lines


def _place_and_date(city: str, language: str) -> str:
    today = date.today()
    if language == "fr":
        formatted = f"{today.day} {_FR_MONTHS[today.month - 1]} {today.year}"
        return f"{city.strip()}, le {formatted}" if city.strip() else f"le {formatted}"
    formatted = today.strftime("%B %d, %Y")
    return f"{city.strip()}, {formatted}" if city.strip() else formatted


def _letter_paragraphs(body: str) -> list[str]:
    return [chunk.strip() for chunk in re.split(r"\n\s*\n", body or "") if chunk.strip()]


def _letter_lines(body: str) -> list[str]:
    """Paragraphs split on blank lines; single newlines inside a block kept."""
    return _letter_paragraphs(body)


def render_letter_pdf(
    *,
    recipient_name: str = "",
    recipient_company: str = "",
    recipient_address: str = "",
    job_title: str = "",
    city: str = "",
    body: str = "",
    basics=None,
    template_key: str = "classic",
    accent_color: str = "#2563EB",
    font_family: str = "helvetica",
    font_size: int = 10,
    line_spacing: float = 1.15,
    language: str = "fr",
) -> bytes:
    regular, bold = PDF_FONTS.get(font_family, PDF_FONTS["helvetica"])
    accent = colors.HexColor(accent_color)
    styles = _pdf_styles(accent, regular, bold, font_size, line_spacing)
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="Lettre de motivation",
    )
    story: list = []
    sender_name, sender_lines = _sender_block(basics)
    if sender_name:
        story.append(Paragraph(escape(sender_name), styles["heading"]))
    for line in sender_lines:
        story.append(_p(line, styles["small"]))
    if sender_name or sender_lines:
        story.append(Spacer(1, 6))
    story.append(_p(_place_and_date(city, language), styles["body"]))
    story.append(Spacer(1, 10))
    for line in (recipient_name, recipient_company, recipient_address):
        if line.strip():
            story.append(_p(line.strip(), styles["body"]))
    if job_title.strip():
        story.append(Spacer(1, 10))
        story.append(
            _p(
                _letter_text(language)["subject"].format(job_title=job_title.strip()),
                styles["heading"],
            )
        )
    story.append(Spacer(1, 10))
    for paragraph in _letter_lines(body):
        story.append(_p(paragraph, styles["body"]))
        story.append(Spacer(1, 6))
    story.append(Spacer(1, 6))
    story.append(_p(_letter_text(language)["politeness"], styles["body"]))
    if sender_name:
        story.append(Spacer(1, 18))
        story.append(Paragraph(escape(sender_name), styles["body"]))
    document.build(story)
    return buffer.getvalue()


def render_letter_docx(
    *,
    recipient_name: str = "",
    recipient_company: str = "",
    recipient_address: str = "",
    job_title: str = "",
    city: str = "",
    body: str = "",
    basics=None,
    template_key: str = "classic",
    accent_color: str = "#2563EB",
    font_family: str = "helvetica",
    font_size: int = 10,
    line_spacing: float = 1.15,
    language: str = "fr",
) -> bytes:
    font = DOCX_FONTS.get(font_family, "Calibri")
    accent = _docx_accent(accent_color)
    document = DocxDocument()
    normal = document.styles["Normal"]
    normal.font.name = font
    normal.font.size = Pt(font_size)
    normal.paragraph_format.line_spacing = line_spacing
    for docx_section in document.sections:
        docx_section.left_margin = Inches(0.7)
        docx_section.right_margin = Inches(0.7)
        docx_section.top_margin = Inches(0.6)
        docx_section.bottom_margin = Inches(0.6)

    def add(text: str, *, bold: bool = False, color=None, size: int | None = None) -> None:
        paragraph = document.add_paragraph()
        run = paragraph.add_run(text)
        run.bold = bold
        run.font.name = font
        if size is not None:
            run.font.size = Pt(size)
        if color is not None:
            run.font.color.rgb = color

    sender_name, sender_lines = _sender_block(basics)
    if sender_name:
        add(sender_name, bold=True, color=accent, size=font_size + 1)
    for line in sender_lines:
        add(line, size=max(font_size - 1, 6), color=RGBColor.from_string("4B5563"))
    if sender_name or sender_lines:
        document.add_paragraph()
    add(_place_and_date(city, language))
    document.add_paragraph()
    for line in (recipient_name, recipient_company, recipient_address):
        if line.strip():
            add(line.strip())
    if job_title.strip():
        document.add_paragraph()
        add(
            _letter_text(language)["subject"].format(job_title=job_title.strip()),
            bold=True,
            color=accent,
        )
    document.add_paragraph()
    for paragraph in _letter_lines(body):
        add(paragraph)
        document.add_paragraph()
    add(_letter_text(language)["politeness"])
    if sender_name:
        document.add_paragraph()
        document.add_paragraph()
        add(sender_name)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()
