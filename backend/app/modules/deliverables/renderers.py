import io
from datetime import UTC, datetime
from typing import Any
from xml.sax.saxutils import escape

from docx import Document as DocxDocument
from docx.shared import Pt
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from pptx import Presentation
from pptx.util import Inches
from pptx.util import Pt as PptxPt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.errors import AppError

FORMAT_MIME: dict[str, str] = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}

FORMAT_EXTENSION: dict[str, str] = {
    "docx": ".docx",
    "pdf": ".pdf",
    "xlsx": ".xlsx",
    "pptx": ".pptx",
}


def render(spec: dict[str, Any], fmt: str) -> bytes:
    if fmt == "docx":
        return _render_docx(spec)
    if fmt == "pdf":
        return _render_pdf(spec)
    if fmt == "xlsx":
        return _render_xlsx(spec)
    if fmt == "pptx":
        return _render_pptx(spec)
    raise AppError(f"Format de livrable non pris en charge : {fmt}")


def _meta_line(spec: dict[str, Any]) -> str:
    template = spec.get("template", {})
    generated = datetime.now(UTC).strftime("%d/%m/%Y %H:%M UTC")
    return (
        f"{template.get('name', 'Livrable')} · version modèle {template.get('version', '1.0')} "
        f"· généré le {generated} · générateur déterministe"
    )


def _sections(spec: dict[str, Any]) -> list[dict[str, Any]]:
    sections = spec.get("sections")
    return sections if isinstance(sections, list) else []


def _sources(spec: dict[str, Any]) -> list[dict[str, Any]]:
    sources = spec.get("sources")
    return sources if isinstance(sources, list) else []


def _location(item: dict[str, Any]) -> str:
    if item.get("page_number"):
        return f"page {item['page_number']}"
    if item.get("sheet_name"):
        return f"feuille {item['sheet_name']}"
    return str(item.get("locator") or "extrait")


def _value(value: Any) -> str:
    if isinstance(value, bool):
        return "oui" if value else "non"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return f"{value:.6f}".rstrip("0").rstrip(".")
    return str(value)


def _render_docx(spec: dict[str, Any]) -> bytes:
    document = DocxDocument()
    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)

    document.add_heading(str(spec.get("title", "Livrable")), level=0)
    meta = document.add_paragraph()
    run = meta.add_run(_meta_line(spec))
    run.italic = True
    run.font.size = Pt(9)

    for section in _sections(spec):
        document.add_heading(str(section.get("heading", "")), level=1)
        kind = section.get("kind")
        body = section.get("body")
        if body:
            for text_block in str(body).split("\n\n"):
                document.add_paragraph(text_block)
        if kind == "bullets":
            for bullet in section.get("bullets", []):
                document.add_paragraph(str(bullet), style="List Bullet")
        if kind == "table":
            _docx_table(document, section)
        if kind == "sources":
            if not _sources(spec):
                document.add_paragraph("Aucune source associée.")
            for source in _sources(spec):
                source_paragraph = document.add_paragraph()
                label = source_paragraph.add_run(
                    f"[{source.get('index')}] {source.get('document_title', 'Document')} "
                    f"— {_location(source)}"
                )
                label.bold = True
                snippet = document.add_paragraph(str(source.get("snippet", "")))
                for run_item in snippet.runs:
                    run_item.italic = True
                    run_item.font.size = Pt(9)

    footer = document.add_paragraph()
    footer_run = footer.add_run(
        "SmartWork AI — livrable généré de façon déterministe, sources tracées."
    )
    footer_run.font.size = Pt(8)
    footer_run.italic = True

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _docx_table(document: Any, section: dict[str, Any]) -> None:
    columns = [str(column) for column in section.get("columns", [])]
    rows = section.get("rows", [])
    if not columns or not rows:
        return
    table = document.add_table(rows=1, cols=len(columns))
    table.style = "Table Grid"
    for index, column in enumerate(columns):
        cell = table.rows[0].cells[index]
        cell.text = column
        for paragraph in cell.paragraphs:
            for run in paragraph.runs:
                run.bold = True
    for row in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row[: len(columns)]):
            cells[index].text = _value(value)


def _render_xlsx(spec: dict[str, Any]) -> bytes:
    workbook = Workbook()
    summary = workbook.active
    summary.title = "Synthèse"
    summary["A1"] = str(spec.get("title", "Livrable"))
    summary["A1"].font = Font(bold=True, size=16)
    summary.merge_cells("A1:G1")
    summary["A2"] = _meta_line(spec)
    summary["A2"].font = Font(italic=True, size=9)
    summary.merge_cells("A2:G2")

    row = 4
    for section in _sections(spec):
        summary.cell(row=row, column=1, value=str(section.get("heading", "")))
        summary.cell(row=row, column=1).font = Font(bold=True, size=12)
        summary.cell(row=row, column=1).fill = PatternFill(
            "solid", start_color="1B2A4A", end_color="1B2A4A"
        )
        summary.cell(row=row, column=1).font = Font(bold=True, size=12, color="FFFFFF")
        summary.merge_cells(start_row=row, start_column=1, end_row=row, end_column=7)
        row += 1

        body = section.get("body")
        if body:
            summary.cell(row=row, column=1, value=str(body))
            summary.cell(row=row, column=1).alignment = Alignment(wrap_text=True, vertical="top")
            summary.merge_cells(start_row=row, start_column=1, end_row=row, end_column=7)
            summary.row_dimensions[row].height = 60
            row += 1

        if section.get("kind") == "bullets":
            for bullet in section.get("bullets", []):
                summary.cell(row=row, column=1, value=f"- {bullet}")
                summary.cell(row=row, column=1).alignment = Alignment(wrap_text=True)
                summary.merge_cells(start_row=row, start_column=1, end_row=row, end_column=7)
                row += 1

        if section.get("kind") == "table" and section.get("rows"):
            columns = [str(column) for column in section.get("columns", [])]
            for index, column in enumerate(columns, start=1):
                cell = summary.cell(row=row, column=index, value=column)
                cell.font = Font(bold=True)
                cell.fill = PatternFill("solid", start_color="DCE6F5", end_color="DCE6F5")
            row += 1
            for data_row in section.get("rows", []):
                for index, value in enumerate(data_row[: len(columns)], start=1):
                    summary.cell(row=row, column=index, value=value)
                row += 1

        if section.get("kind") == "sources":
            for source in _sources(spec):
                summary.cell(
                    row=row,
                    column=1,
                    value=f"[{source.get('index')}] {source.get('document_title', 'Document')} "
                    f"— {_location(source)}",
                )
                summary.cell(row=row, column=1).font = Font(bold=True)
                summary.merge_cells(start_row=row, start_column=1, end_row=row, end_column=7)
                row += 1
                summary.cell(row=row, column=1, value=str(source.get("snippet", "")))
                summary.cell(row=row, column=1).alignment = Alignment(wrap_text=True)
                summary.merge_cells(start_row=row, start_column=1, end_row=row, end_column=7)
                row += 1
        row += 1

    widths = [30, 26, 10, 14, 14, 12, 12]
    for index, width in enumerate(widths, start=1):
        summary.column_dimensions[get_column_letter(index)].width = width

    sources_sheet = workbook.create_sheet("Sources")
    headers = ["N°", "Document", "Version", "Emplacement", "Extrait", "Score"]
    sources_sheet.append(headers)
    for cell in sources_sheet[1]:
        cell.font = Font(bold=True)
    for source in _sources(spec):
        sources_sheet.append(
            [
                source.get("index"),
                source.get("document_title"),
                source.get("version_number"),
                _location(source),
                source.get("snippet"),
                source.get("score"),
            ]
        )
    for index, width in enumerate([6, 30, 10, 20, 80, 10], start=1):
        sources_sheet.column_dimensions[get_column_letter(index)].width = width

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _render_pptx(spec: dict[str, Any]) -> bytes:
    presentation = Presentation()
    title_slide = presentation.slides.add_slide(presentation.slide_layouts[0])
    title_slide.shapes.title.text = str(spec.get("title", "Livrable"))
    subtitle = title_slide.placeholders[1]
    subtitle.text = _meta_line(spec)

    for section in _sections(spec):
        if section.get("kind") == "sources":
            continue
        slide = presentation.slides.add_slide(presentation.slide_layouts[5])
        slide.shapes.title.text = str(section.get("heading", ""))
        left, top = Inches(0.6), Inches(1.4)
        width, height = Inches(8.8), Inches(5.4)

        rows = section.get("rows") or []
        columns = section.get("columns") or []
        if section.get("kind") == "table" and rows and columns:
            shape = slide.shapes.add_table(
                min(len(rows), 10) + 1,
                len(columns),
                left,
                top,
                width,
                height,
            )
            table = shape.table
            for index, column in enumerate(columns):
                cell = table.cell(0, index)
                cell.text = str(column)
                for paragraph in cell.text_frame.paragraphs:
                    for run in paragraph.runs:
                        run.font.size = PptxPt(9)
                        run.font.bold = True
            for row_index, data_row in enumerate(rows[:10], start=1):
                for column_index, value in enumerate(data_row[: len(columns)]):
                    cell = table.cell(row_index, column_index)
                    cell.text = _value(value)
                    for paragraph in cell.text_frame.paragraphs:
                        for run in paragraph.runs:
                            run.font.size = PptxPt(8)
            continue

        textbox = slide.shapes.add_textbox(left, top, width, height)
        frame = textbox.text_frame
        frame.word_wrap = True
        lines: list[str] = []
        body = section.get("body")
        if body:
            lines.extend(str(body).split("\n\n"))
        if section.get("kind") == "bullets":
            lines.extend(f"- {bullet}" for bullet in section.get("bullets", []))
        if not lines:
            lines = ["Aucun contenu."]
        for index, line in enumerate(lines):
            paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
            paragraph.text = line
            for run in paragraph.runs:
                run.font.size = PptxPt(14)

    sources_slide = presentation.slides.add_slide(presentation.slide_layouts[5])
    sources_slide.shapes.title.text = "Sources"
    textbox = sources_slide.shapes.add_textbox(
        Inches(0.6), Inches(1.4), Inches(8.8), Inches(5.4)
    )
    frame = textbox.text_frame
    frame.word_wrap = True
    sources = _sources(spec)
    if not sources:
        frame.text = "Aucune source associée."
    for index, source in enumerate(sources[:10]):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = (
            f"[{source.get('index')}] {source.get('document_title', 'Document')} "
            f"— {_location(source)}"
        )
        for run in paragraph.runs:
            run.font.size = PptxPt(11)

    buffer = io.BytesIO()
    presentation.save(buffer)
    return buffer.getvalue()


def _pdf_safe(value: Any) -> str:
    text = str(value)
    replacements = {
        "…": "...",
        "—": "-",
        "–": "-",
        "’": "'",
        "“": '"',
        "”": '"',
        "€": "EUR",
        "\u202f": " ",
        "\u00a0": " ",
    }
    for source, target in replacements.items():
        text = text.replace(source, target)
    return text.encode("latin-1", "replace").decode("latin-1")


def _render_pdf(spec: dict[str, Any]) -> bytes:
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=str(spec.get("title", "Livrable")),
        author="SmartWork AI",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "SwTitle", parent=styles["Title"], fontSize=21, leading=26, spaceAfter=6
    )
    meta_style = ParagraphStyle(
        "SwMeta", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#4B5563")
    )
    heading_style = ParagraphStyle(
        "SwHeading",
        parent=styles["Heading2"],
        fontSize=13,
        leading=17,
        spaceBefore=12,
        spaceAfter=4,
        textColor=colors.HexColor("#1B2A4A"),
    )
    body_style = ParagraphStyle(
        "SwBody", parent=styles["Normal"], fontSize=10, leading=14, spaceAfter=4
    )
    bullet_style = ParagraphStyle(
        "SwBullet", parent=body_style, leftIndent=12, bulletIndent=2
    )
    small_style = ParagraphStyle(
        "SwSmall",
        parent=body_style,
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#374151"),
    )
    cell_style = ParagraphStyle(
        "SwCell", parent=styles["Normal"], fontSize=7.5, leading=9
    )
    header_cell_style = ParagraphStyle(
        "SwCellHeader",
        parent=cell_style,
        textColor=colors.white,
        fontName="Helvetica-Bold",
    )

    story: list[Any] = [
        Paragraph(escape(_pdf_safe(spec.get("title", "Livrable"))), title_style),
        Paragraph(escape(_pdf_safe(_meta_line(spec))), meta_style),
        Spacer(1, 6),
    ]

    for section in _sections(spec):
        story.append(Paragraph(escape(_pdf_safe(section.get("heading", ""))), heading_style))
        body = section.get("body")
        if body:
            for paragraph in str(body).split("\n\n"):
                story.append(Paragraph(escape(_pdf_safe(paragraph)), body_style))
        if section.get("kind") == "bullets":
            for bullet in section.get("bullets", []):
                story.append(
                    Paragraph(f"- {escape(_pdf_safe(bullet))}", bullet_style)
                )
        if section.get("kind") == "table" and section.get("rows"):
            columns = [str(column) for column in section.get("columns", [])]
            data: list[list[Any]] = [
                [Paragraph(escape(_pdf_safe(column)), header_cell_style) for column in columns]
            ]
            for row in section.get("rows", []):
                data.append(
                    [
                        Paragraph(escape(_pdf_safe(_value(value))), cell_style)
                        for value in row[: len(columns)]
                    ]
                )
            table = Table(
                data,
                repeatRows=1,
                hAlign="LEFT",
                colWidths=[40 * mm, 28 * mm, 16 * mm, 22 * mm, 22 * mm, 20 * mm, 20 * mm],
            )
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1B2A4A")),
                        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B8C2D6")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        (
                            "ROWBACKGROUNDS",
                            (0, 1),
                            (-1, -1),
                            [colors.white, colors.HexColor("#F3F6FB")],
                        ),
                        ("LEFTPADDING", (0, 0), (-1, -1), 3),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                        ("TOPPADDING", (0, 0), (-1, -1), 2),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ]
                )
            )
            story.append(Spacer(1, 4))
            story.append(table)
        if section.get("kind") == "sources":
            if not _sources(spec):
                story.append(Paragraph("Aucune source associée.", body_style))
            for source in _sources(spec):
                story.append(
                    Paragraph(
                        f"<b>[{source.get('index')}] "
                        f"{escape(_pdf_safe(source.get('document_title', 'Document')))}</b>"
                        f" - {escape(_pdf_safe(_location(source)))}",
                        body_style,
                    )
                )
                story.append(
                    Paragraph(escape(_pdf_safe(source.get("snippet", ""))), small_style)
                )

    document.build(story, onFirstPage=_pdf_footer, onLaterPages=_pdf_footer)
    return buffer.getvalue()


def _pdf_footer(canvas: Any, document: Any) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#6B7280"))
    canvas.drawString(18 * mm, 10 * mm, "SmartWork AI - generation deterministe, sources tracees")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {document.page}")
    canvas.restoreState()
