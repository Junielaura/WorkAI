import csv
import io
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import docx
import fitz  # PyMuPDF
import openpyxl
from docx.document import Document as DocxDocument

from app.core.config import settings
from app.core.errors import UnsupportedMediaTypeError


@dataclass
class ExtractedBlock:
    text: str
    page_number: int | None = None
    sheet_name: str | None = None
    locator: str | None = None
    from_ocr: bool = False


# Mirrors PHOTO_MAX_BYTES in app/modules/cv/service.py (photo upload limit) — keep in sync.
PHOTO_MAX_BYTES = 2 * 1024 * 1024
_PHOTO_MIN_EDGE = 100
_PHOTO_MIN_DOCX_BYTES = 5 * 1024
_PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def extract_photo(path: Path, extension: str) -> tuple[bytes, str] | None:
    """Best-effort : (octets, ext sans point) de la photo probable, ou None. Ne lève jamais."""
    try:
        if extension == ".pdf":
            return _extract_photo_pdf(path)
        if extension == ".docx":
            return _extract_photo_docx(path)
    except Exception:  # noqa: BLE001 - la photo est optionnelle pour l'import
        return None
    return None


def _extract_photo_pdf(path: Path) -> tuple[bytes, str] | None:
    candidates: list[tuple[tuple[bool, bool, int], bytes, str]] = []
    with fitz.open(str(path)) as document:
        for page_index, page in enumerate(document):
            for image in page.get_images(full=True):
                xref, width, height = image[0], image[2], image[3]
                if width < _PHOTO_MIN_EDGE or height < _PHOTO_MIN_EDGE:
                    continue
                extracted = document.extract_image(xref)
                data = extracted.get("image") or b""
                ext = (extracted.get("ext") or "").lower()
                if not data or f".{ext}" not in _PHOTO_EXTENSIONS or len(data) > PHOTO_MAX_BYTES:
                    continue
                # First page first, then portrait, then largest area.
                key = (page_index == 0, height >= width, width * height)
                candidates.append((key, data, ext))
    if not candidates:
        return None
    candidates.sort(key=lambda c: c[0], reverse=True)
    _, data, ext = candidates[0]
    return data, ext


def _portrait_docx_media_parts(document: DocxDocument) -> set[str]:
    """Partnames of inline shapes that are portrait (height > width); defensive."""
    portrait: set[str] = set()
    try:
        for shape in document.inline_shapes:
            try:
                if not (shape.height > shape.width):
                    continue
                embed = None
                for element in shape._inline.iter():
                    for attr, value in element.attrib.items():
                        if attr.endswith("}embed") or attr.endswith(":embed"):
                            embed = value
                            break
                    if embed:
                        break
                if not embed:
                    continue
                part = document.part.related_parts.get(embed)
                if part is not None:
                    portrait.add(str(part.partname).lower())
            except Exception:  # noqa: BLE001 - best-effort shape mapping
                continue
    except Exception:  # noqa: BLE001
        return set()
    return portrait


def _extract_photo_docx(path: Path) -> tuple[bytes, str] | None:
    document = docx.Document(str(path))
    candidates: list[tuple[int, bytes, str, str]] = []
    for part in document.part.package.iter_parts():
        partname = str(part.partname).lower()
        if "/media/" not in partname or not partname.endswith(tuple(_PHOTO_EXTENSIONS)):
            continue
        data = part.blob
        if len(data) < _PHOTO_MIN_DOCX_BYTES or len(data) > PHOTO_MAX_BYTES:
            continue
        candidates.append((len(data), data, partname.rsplit(".", 1)[-1], partname))
    if not candidates:
        return None
    portrait_parts = _portrait_docx_media_parts(document)
    pool = [c for c in candidates if c[3] in portrait_parts] or candidates
    pool.sort(key=lambda c: c[0], reverse=True)
    _, data, ext, _ = pool[0]
    return data, ext


def _page_has_large_image(page: fitz.Page) -> bool:
    try:
        page_area = page.rect.width * page.rect.height
        if page_area <= 0:
            return False
        for image in page.get_images(full=True):
            xref, width, height = image[0], image[2], image[3]
            if width < 100 or height < 100:
                continue
            try:
                rects = page.get_image_rects(xref)
            except Exception:  # noqa: BLE001
                continue
            for rect in rects:
                if rect.width * rect.height >= 0.15 * page_area:
                    return True
    except Exception:  # noqa: BLE001 - detection is best-effort
        return False
    return False


def _extract_pdf(path: Path) -> list[ExtractedBlock]:
    blocks: list[ExtractedBlock] = []
    with fitz.open(str(path)) as document:
        for index, page in enumerate(document, start=1):
            native_text = _pdf_page_text(page).strip()
            text = native_text
            used_ocr = False
            if not text:
                text = _ocr_pdf_page(page)
                used_ocr = bool(text)
            if text:
                blocks.append(
                    ExtractedBlock(
                        text=text,
                        page_number=index,
                        locator=f"page {index}",
                        from_ocr=used_ocr,
                    )
                )
            # Page mixte : court texte natif + gros bloc image scanné -> OCR complémentaire.
            # Conditionné sur le natif (pas sur `text` OCRisé) : une page scannée
            # (natif vide) est OCRisée exactement une fois, ci-dessus.
            if native_text and len(native_text) < 400 and _page_has_large_image(page):
                try:
                    ocr_text = _ocr_pdf_page(page)
                except Exception:  # noqa: BLE001
                    ocr_text = ""
                if ocr_text:
                    native = {
                        line.strip().lower() for line in native_text.splitlines() if line.strip()
                    }
                    extra = [
                        line
                        for line in ocr_text.splitlines()
                        if line.strip() and line.strip().lower() not in native
                    ]
                    if extra:
                        blocks.append(
                            ExtractedBlock(
                                text="\n".join(extra).strip(),
                                page_number=index,
                                locator=f"page {index} (ocr)",
                                from_ocr=True,
                            )
                        )
    return blocks


def _pdf_page_text(page: fitz.Page) -> str:
    raw = [block for block in page.get_text("blocks") if block[6] == 0 and block[4].strip()]
    if not raw:
        return page.get_text("text").strip()
    width = page.rect.width or 595.0
    # 3 colonnes d'abord : un découpage 2 colonnes peut « réussir » (col.1 | col.2+3)
    # sur une vraie page 3 colonnes. L'acceptation 3 col. exige ≥2 blocs/bande, ≤1 traversant.
    three = _pdf_three_column_text(raw, width)
    if three is not None:
        return three
    split = _find_column_gutter(raw, width)
    if split is None:
        ordered = sorted(raw, key=lambda b: (round(b[1] / 4), b[0]))
        return "\n".join(b[4].strip() for b in ordered).strip()
    margin = 12.0
    crossing = [b for b in raw if b[0] < split - margin and b[2] > split + margin]
    left = [b for b in raw if b not in crossing and b[2] <= split + margin]
    right = [b for b in raw if b not in crossing and b not in left and b[0] >= split - margin]
    top_limit = min((b[1] for b in left + right), default=0) + 6
    top = sorted((b for b in crossing if b[1] < top_limit), key=lambda b: (b[1], b[0]))
    rest = [b for b in crossing if b[1] >= top_limit]
    ordered = (
        top
        + sorted(left, key=lambda b: (b[1], b[0]))
        + sorted(right, key=lambda b: (b[1], b[0]))
        + sorted(rest, key=lambda b: (b[1], b[0]))
    )
    return "\n".join(b[4].strip() for b in ordered).strip()


def _pdf_three_column_text(raw: list, width: float) -> str | None:
    margin = 12.0
    for f1, f2 in ((0.30, 0.60), (0.25, 0.50), (0.33, 0.66)):
        s1, s2 = width * f1, width * f2
        crossing = [
            b
            for b in raw
            if (b[0] < s1 - margin and b[2] > s1 + margin)
            or (b[0] < s2 - margin and b[2] > s2 + margin)
        ]
        if len(crossing) > 1:
            continue
        bands: list[list] = [[], [], []]
        for block in raw:
            if block in crossing:
                continue
            centre = (block[0] + block[2]) / 2
            if centre < s1:
                bands[0].append(block)
            elif centre < s2:
                bands[1].append(block)
            else:
                bands[2].append(block)
        if any(len(band) < 2 for band in bands):
            continue
        band_blocks = [b for band in bands for b in band]
        top_limit = min((b[1] for b in band_blocks), default=0) + 6
        top = sorted((b for b in crossing if b[1] < top_limit), key=lambda b: (b[1], b[0]))
        rest = [b for b in crossing if b[1] >= top_limit]
        ordered = top
        for band in bands:
            ordered += sorted(band, key=lambda b: (b[1], b[0]))
        ordered += sorted(rest, key=lambda b: (b[1], b[0]))
        return "\n".join(b[4].strip() for b in ordered).strip()
    return None


def _find_column_gutter(raw: list, width: float) -> float | None:
    best: tuple[int, float] | None = None
    for fraction in (0.32, 0.36, 0.4, 0.44, 0.48, 0.52):
        split = width * fraction
        crossing = sum(1 for b in raw if b[0] < split - 12 and b[2] > split + 12)
        left_n = sum(1 for b in raw if b[2] <= split + 12)
        right_n = sum(1 for b in raw if b[0] >= split - 12)
        if left_n < 2 or right_n < 2:
            continue
        score = crossing
        if best is None or score < best[0]:
            best = (score, split)
    if best is not None and best[0] <= 1:
        return best[1]
    return None


def _ocr_pdf_page(page: fitz.Page) -> str:
    """Try Tesseract OCR for a scanned page; return empty when unavailable."""
    try:
        try:
            textpage = page.get_textpage_ocr(language="eng+fra")
        except TypeError:
            textpage = page.get_textpage_ocr()
        return page.get_text("text", textpage=textpage).strip()
    except Exception:  # noqa: BLE001 - OCR is optional at runtime
        return ""


def _docx_table_lines(table) -> list[str]:
    lines: list[str] = []
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                # Hors txbxContent descendant : la zone sera émise comme bloc propre (dédup).
                text = _docx_paragraph_text(paragraph._p)
                if text:
                    lines.append(text)
            for nested in cell.tables:
                for nested_row in nested.rows:
                    for nested_cell in nested_row.cells:
                        for nested_paragraph in nested_cell.paragraphs:
                            nested_text = _docx_paragraph_text(nested_paragraph._p)
                            if nested_text:
                                lines.append(nested_text)
    # Drop consecutive repeats produced by merged cells.
    unique_lines: list[str] = []
    for line in lines:
        if not unique_lines or unique_lines[-1].lower() != line.lower():
            unique_lines.append(line)
    return unique_lines


def _under_fallback(element) -> bool:
    parent = element.getparent()
    while parent is not None:
        if str(parent.tag).endswith("}Fallback"):
            return True
        parent = parent.getparent()
    return False


def _docx_zone_text(element) -> str:
    from docx.oxml.ns import qn

    lines = []
    for paragraph in element.iter(qn("w:p")):
        text = "".join(node.text or "" for node in paragraph.iter(qn("w:t"))).strip()
        if text:
            lines.append(text)
    return "\n".join(lines)


def _docx_descendant_zone_blocks(
    element, seen: set[str], counter: list[int]
) -> list[ExtractedBlock]:
    """Zones txbxContent (hors Fallback) et formes DrawingML a:p descendantes, dédup globale."""
    from docx.oxml.ns import qn

    blocks: list[ExtractedBlock] = []
    try:
        zones = [z for z in element.iter(qn("w:txbxContent")) if not _under_fallback(z)]
    except Exception:  # noqa: BLE001
        zones = []
    try:
        # a:p inside any txbxContent (incl. Fallback) is covered / deferred to fallback pass.
        all_zones = list(element.iter(qn("w:txbxContent")))
        covered: set[int] = set()
        for zone in all_zones:
            for node in zone.iter():
                covered.add(id(node))
        shapes = [p for p in element.iter(qn("a:p")) if id(p) not in covered]
    except Exception:  # noqa: BLE001
        shapes = []
    for zone in zones:
        try:
            text = _docx_zone_text(zone)
        except Exception:  # noqa: BLE001
            continue
        if text and text not in seen:
            seen.add(text)
            counter[0] += 1
            blocks.append(ExtractedBlock(text=text, locator=f"textbox {counter[0]}"))
    for shape_paragraph in shapes:
        try:
            text = "".join(
                node.text or "" for node in shape_paragraph.iter(qn("a:t"))
            ).strip()
        except Exception:  # noqa: BLE001
            continue
        if text and text not in seen:
            seen.add(text)
            counter[0] += 1
            blocks.append(ExtractedBlock(text=text, locator=f"shape {counter[0]}"))
    return blocks


def _docx_paragraph_text(element) -> str:
    """Texte w:t d'un w:p hors txbxContent descendant (évite le doublon zone déjà émise)."""
    from docx.oxml.ns import qn

    parts = []
    for node in element.iter(qn("w:t")):
        parent = node.getparent()
        in_zone = False
        while parent is not None and parent is not element:
            if str(parent.tag).endswith("}txbxContent"):
                in_zone = True
                break
            parent = parent.getparent()
        if not in_zone:
            parts.append(node.text or "")
    return "".join(parts).strip()


def _extract_docx(path: Path) -> list[ExtractedBlock]:
    from docx.table import Table

    blocks: list[ExtractedBlock] = []
    document = docx.Document(str(path))
    header_texts: list[str] = []
    for section in document.sections:
        for part in (section.header, section.footer):
            for paragraph in part.paragraphs:
                text = paragraph.text.strip()
                if text:
                    header_texts.append(text)
            for table in part.tables:
                for row in table.rows:
                    for cell in row.cells:
                        for line in cell.text.splitlines():
                            line = line.strip()
                            if line:
                                header_texts.append(line)
    if header_texts:
        blocks.append(ExtractedBlock(text="\n".join(header_texts), locator="header/footer"))
    seen_zones: set[str] = set()
    zone_counter = [0]
    paragraph_index = 0
    table_index = 0
    body = document.element.body
    for element in body.iterchildren():
        tag = str(element.tag)
        if tag.endswith("}p"):
            paragraph_index += 1
            text = _docx_paragraph_text(element)
            if text:
                blocks.append(ExtractedBlock(text=text, locator=f"paragraph {paragraph_index}"))
            blocks.extend(_docx_descendant_zone_blocks(element, seen_zones, zone_counter))
        elif tag.endswith("}tbl"):
            table_index += 1
            table = Table(element, document)
            text = "\n".join(_docx_table_lines(table))
            if text:
                blocks.append(ExtractedBlock(text=text, locator=f"table {table_index}"))
            blocks.extend(_docx_descendant_zone_blocks(element, seen_zones, zone_counter))
        elif tag.endswith("}txbxContent"):
            blocks.extend(_docx_descendant_zone_blocks(element, seen_zones, zone_counter))
        else:
            # Autres enfants directs (ex. forme encapsulée) : rattrapage zones/formes.
            try:
                blocks.extend(
                    _docx_descendant_zone_blocks(element, seen_zones, zone_counter)
                )
            except Exception:  # noqa: BLE001
                pass
    # Second passage Fallback global (zones VML héritées), dédup contre le parcours ordonné.
    try:
        blocks.extend(_docx_textbox_blocks(document, seen=seen_zones))
    except Exception:  # noqa: BLE001 - les zones de texte sont un bonus, jamais bloquant
        pass
    return blocks


def _docx_textbox_blocks(
    document: DocxDocument, seen: set[str] | None = None
) -> list[ExtractedBlock]:
    from docx.oxml.ns import qn

    zones = list(document.element.body.iter(qn("w:txbxContent")))
    ordered = [z for z in zones if not _under_fallback(z)] + [
        z for z in zones if _under_fallback(z)
    ]
    if seen is None:
        seen = set()
    blocks: list[ExtractedBlock] = []
    for zone in ordered:
        text = _docx_zone_text(zone)
        if text and text not in seen:
            seen.add(text)
            blocks.append(ExtractedBlock(text=text, locator=f"textbox {len(blocks) + 1}"))
    return blocks


def _extract_xlsx(path: Path) -> list[ExtractedBlock]:
    blocks: list[ExtractedBlock] = []
    workbook = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
    try:
        for worksheet in workbook.worksheets:
            lines: list[str] = []
            for row in worksheet.iter_rows(values_only=True):
                cells = [str(value).strip() for value in row if value not in (None, "")]
                if cells:
                    lines.append(" | ".join(cells))
            text = "\n".join(lines).strip()
            if text:
                blocks.append(
                    ExtractedBlock(
                        text=text,
                        sheet_name=worksheet.title,
                        locator=f"sheet {worksheet.title}",
                    )
                )
    finally:
        workbook.close()
    return blocks


def _extract_csv(path: Path) -> list[ExtractedBlock]:
    raw = path.read_bytes()
    try:
        decoded = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        decoded = raw.decode("latin-1")
    reader = csv.reader(io.StringIO(decoded))
    lines: list[str] = []
    for row in reader:
        cells = [cell.strip() for cell in row if cell.strip()]
        if cells:
            lines.append(" | ".join(cells))
    text = "\n".join(lines).strip()
    return [ExtractedBlock(text=text, locator="csv")] if text else []


def _extract_doc(path: Path) -> list[ExtractedBlock]:
    binary = shutil.which("antiword")
    if binary is None:
        raise UnsupportedMediaTypeError(
            "Lecture des fichiers Word (.doc) indisponible. Réenregistrez le CV en .docx ou PDF."
        )
    try:
        completed = subprocess.run(
            [binary, "-m", "UTF-8.txt", str(path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        completed = None
    text = completed.stdout.strip() if completed is not None and completed.returncode == 0 else ""
    if not text:
        raise UnsupportedMediaTypeError(
            "Impossible de lire ce fichier Word (.doc). Réenregistrez-le en .docx ou PDF."
        )
    return [ExtractedBlock(text=text, locator="doc")]


_OCR_IMAGE_ERROR = (
    "OCR indisponible pour ce fichier image. "
    "Installez Tesseract ou importez un PDF/DOCX texte."
)


def _extract_image(path: Path) -> list[ExtractedBlock]:
    if shutil.which("tesseract") is None:
        raise UnsupportedMediaTypeError(_OCR_IMAGE_ERROR)
    blocks: list[ExtractedBlock] = []
    with fitz.open(str(path)) as document:
        for index, page in enumerate(document, start=1):
            text = _ocr_pdf_page(page).strip()
            if text:
                blocks.append(
                    ExtractedBlock(
                        text=text,
                        page_number=index,
                        locator=f"page {index} (ocr)",
                        from_ocr=True,
                    )
                )
    if not blocks:
        raise UnsupportedMediaTypeError(_OCR_IMAGE_ERROR)
    return blocks


_EXTRACTORS = {
    ".pdf": _extract_pdf,
    ".doc": _extract_doc,
    ".docx": _extract_docx,
    ".xlsx": _extract_xlsx,
    ".csv": _extract_csv,
    ".png": _extract_image,
    ".jpg": _extract_image,
    ".jpeg": _extract_image,
}


def extract_blocks(path: Path, extension: str) -> list[ExtractedBlock]:
    extractor = _EXTRACTORS.get(extension)
    if extractor is None:
        raise UnsupportedMediaTypeError(f"Cannot extract content from '{extension}'")
    return extractor(path)


def chunk_text(
    text: str,
    *,
    max_chars: int | None = None,
    overlap: int | None = None,
) -> list[str]:
    max_chars = max_chars or settings.CHUNK_MAX_CHARS
    overlap = overlap if overlap is not None else settings.CHUNK_OVERLAP_CHARS
    normalized = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not normalized:
        return []
    if len(normalized) <= max_chars:
        return [normalized]

    chunks: list[str] = []
    start = 0
    length = len(normalized)
    while start < length:
        end = min(start + max_chars, length)
        if end < length:
            window = normalized[start:end]
            cut = max(window.rfind("\n\n"), window.rfind(". "), window.rfind("\n"))
            if cut > max_chars * 0.5:
                end = start + cut + 1
        piece = normalized[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= length:
            break
        start = max(end - overlap, start + 1)
    return chunks
