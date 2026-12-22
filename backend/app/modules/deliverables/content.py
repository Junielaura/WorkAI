import csv
import math
import re
import uuid
from itertools import islice
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.deliverables.templates import DeliverableTemplate
from app.modules.documents import service as documents_service
from app.modules.documents.models import Document
from app.services.storage import resolve_path

NUMERIC_COLUMNS = [
    "Source",
    "Colonne",
    "Lignes",
    "Somme",
    "Moyenne",
    "Minimum",
    "Maximum",
]

Source = dict[str, Any]
Section = dict[str, Any]


def build_content_spec(
    db: Session,
    *,
    organization_id: uuid.UUID,
    template: DeliverableTemplate,
    title: str,
    instruction: str | None,
    documents: list[Document],
    sources_override: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if sources_override is None:
        raw_sources = _collect_sources(
            db,
            organization_id=organization_id,
            documents=documents,
            instruction=instruction,
        )
    else:
        raw_sources = [_from_override(item) for item in sources_override]

    sources = _index_sources(raw_sources)
    numeric_rows = _collect_numeric_rows(documents)
    sections = _build_sections(
        template,
        title=title,
        instruction=instruction,
        sources=sources,
        numeric_rows=numeric_rows,
        document_count=len(documents),
    )
    return {
        "title": title,
        "template": {
            "key": template.key,
            "name": template.name,
            "version": template.version,
        },
        "generator": {"provider": "deterministic", "model": "deterministic-v1"},
        "instruction": instruction,
        "source_document_count": len(documents),
        "sections": sections,
        "sources": [_public_source(item) for item in sources],
    }


def _collect_sources(
    db: Session,
    *,
    organization_id: uuid.UUID,
    documents: list[Document],
    instruction: str | None,
) -> list[Source]:
    document_ids = [document.id for document in documents]
    results: list[Source] = []
    if instruction and instruction.strip():
        _, found = documents_service.search_chunks(
            db,
            organization_id=organization_id,
            query=instruction,
            limit=settings.DELIVERABLE_MAX_EXCERPTS,
            document_ids=document_ids,
        )
        results.extend(found)

    if not results:
        for document in documents:
            version = documents_service.latest_version(db, document)
            if version is None or version.status != "ready":
                continue
            chunks, _ = documents_service.list_chunks(db, document, limit=2)
            for chunk in chunks:
                results.append(
                    {
                        "chunk_id": chunk.id,
                        "document_id": document.id,
                        "document_title": document.title,
                        "version_number": version.version_number,
                        "content": chunk.content,
                        "page_number": chunk.page_number,
                        "sheet_name": chunk.sheet_name,
                        "locator": chunk.locator,
                        "score": 0.0,
                    }
                )
    return results


def _from_override(item: dict[str, Any]) -> Source:
    return {
        "chunk_id": item.get("chunk_id"),
        "document_id": item.get("document_id"),
        "document_title": item.get("document_title", "Document"),
        "version_number": item.get("version_number", 1),
        "content": item.get("content") or item.get("snippet", ""),
        "page_number": item.get("page_number"),
        "sheet_name": item.get("sheet_name"),
        "locator": item.get("locator"),
        "score": item.get("score", 0.0),
    }


def _index_sources(items: list[Source]) -> list[Source]:
    indexed: list[Source] = []
    seen: set[Any] = set()
    for item in items:
        signature = item.get("chunk_id") or (
            item.get("document_id"),
            item.get("page_number"),
            item.get("sheet_name"),
            item.get("content", "")[:80],
        )
        if signature in seen:
            continue
        seen.add(signature)
        if not str(item.get("content", "")).strip():
            continue
        indexed.append({**item, "index": len(indexed) + 1})
        if len(indexed) >= settings.DELIVERABLE_MAX_EXCERPTS:
            break
    return indexed


def _public_source(item: Source) -> dict[str, Any]:
    return {
        "index": item["index"],
        "document_id": item.get("document_id"),
        "chunk_id": item.get("chunk_id"),
        "document_title": item["document_title"],
        "version_number": item["version_number"],
        "locator": item.get("locator"),
        "page_number": item.get("page_number"),
        "sheet_name": item.get("sheet_name"),
        "snippet": str(item.get("content", ""))[:1500],
        "score": float(item.get("score", 0.0)),
    }


def _build_sections(
    template: DeliverableTemplate,
    *,
    title: str,
    instruction: str | None,
    sources: list[Source],
    numeric_rows: list[list[Any]],
    document_count: int,
) -> list[Section]:
    sections: list[Section] = []
    for spec in template.sections:
        if spec.kind == "table":
            sections.append(
                {
                    "key": spec.key,
                    "heading": spec.heading,
                    "kind": "table",
                    "body": None if numeric_rows else _no_data_message(),
                    "columns": NUMERIC_COLUMNS if numeric_rows else [],
                    "rows": numeric_rows,
                }
            )
            continue
        if spec.kind == "sources":
            sections.append(
                {
                    "key": spec.key,
                    "heading": spec.heading,
                    "kind": "sources",
                    "body": None,
                }
            )
            continue
        if spec.kind == "bullets":
            bullets = _section_bullets(spec.key, sources, template, numeric_rows)
            sections.append(
                {
                    "key": spec.key,
                    "heading": spec.heading,
                    "kind": "bullets",
                    "bullets": bullets,
                }
            )
            continue
        sections.append(
            {
                "key": spec.key,
                "heading": spec.heading,
                "kind": "paragraph",
                "body": _section_paragraph(
                    spec.key,
                    title=title,
                    instruction=instruction,
                    sources=sources,
                    numeric_rows=numeric_rows,
                    document_count=document_count,
                    template=template,
                ),
            }
        )
    return sections


def _section_paragraph(
    key: str,
    *,
    title: str,
    instruction: str | None,
    sources: list[Source],
    numeric_rows: list[list[Any]],
    document_count: int,
    template: DeliverableTemplate,
) -> str:
    if key == "context":
        titles = ", ".join(
            sorted({str(source["document_title"]) for source in sources})
        ) or "aucun document"
        parts = [
            f"Ce livrable « {title} » a été généré de façon déterministe à partir "
            f"de {document_count} document(s) source : {titles}."
        ]
        if instruction:
            parts.append(f"Consigne prise en compte : {instruction.strip()}")
        parts.append(
            "Les valeurs numériques proviennent uniquement des données présentes "
            "dans les sources ; aucune estimation n'est ajoutée."
        )
        return " ".join(parts)
    if key == "summary":
        return (
            "Cette synthèse reprend les passages les plus pertinents des sources "
            "sélectionnées. Les citations [n] renvoient à la liste des sources en "
            "fin de livrable ; aucun fait ni chiffre n'est inventé."
        )
    if key == "overview":
        return (
            "Ce classeur présente les agrégats calculés à partir des fichiers "
            "tabulaires joints et les extraits utiles des documents sélectionnés. "
            "Chaque valeur peut être reliée à sa source."
        )
    if key == "data_notes":
        if numeric_rows:
            return (
                f"{len(numeric_rows)} agrégat(s) calculé(s) à partir des fichiers "
                "tabulaires joints. Chaque ligne indique la source, la colonne, le "
                "nombre de valeurs, la somme, la moyenne, le minimum et le maximum."
            )
        return _no_data_message()
    paragraphs = [_quote(source) for source in sources[:3]]
    if not paragraphs:
        return "Aucun extrait exploitable dans les sources sélectionnées."
    return "\n\n".join(paragraphs)


def _section_bullets(
    key: str,
    sources: list[Source],
    template: DeliverableTemplate,
    numeric_rows: list[list[Any]],
) -> list[str]:
    if key in {"key_points", "analysis"}:
        bullets = [_quote(source) for source in sources[:5]]
        if bullets:
            return bullets
        return ["Aucun extrait exploitable dans les sources sélectionnées."]
    if key == "next_steps":
        steps = ["Vérifier les extraits et les chiffres avec les documents sources."]
        if not numeric_rows:
            steps.append(
                "Importer un fichier CSV ou XLSX si des indicateurs numériques sont attendus."
            )
        if template.requires_approval:
            steps.append(
                "Faire valider le livrable par un validateur avant toute diffusion."
            )
        else:
            steps.append("Relire le livrable avant diffusion.")
        return steps
    return ["Aucun contenu spécifique pour cette section."]


def _quote(source: Source) -> str:
    text = _truncate(str(source.get("content", "")), 420)
    return f"{text} [{source['index']}]"


def _no_data_message() -> str:
    return (
        "Aucune donnée numérique exploitable (CSV/XLSX) n'a été trouvée dans les "
        "sources sélectionnées. Aucun chiffre n'est inventé."
    )


def _truncate(text: str, limit: int) -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    if len(clean) <= limit:
        return clean
    cut = clean[:limit].rsplit(" ", 1)[0].rstrip(" ,;:")
    return f"{cut}..."


def _collect_numeric_rows(documents: list[Document]) -> list[list[Any]]:
    rows: list[list[Any]] = []
    for document in documents:
        if document.status != "ready":
            continue
        if document.extension not in {".csv", ".xlsx"}:
            continue
        versions = document.versions
        if not versions:
            continue
        version = max(versions, key=lambda item: item.version_number)
        try:
            path = resolve_path(version.storage_key)
        except Exception:  # noqa: BLE001 - missing file shouldn't break generation
            continue
        try:
            if document.extension == ".csv":
                rows.extend(_csv_numeric_rows(path, document.title))
            else:
                rows.extend(_xlsx_numeric_rows(path, document.title))
        except Exception:  # noqa: BLE001 - malformed table is skipped, never invented
            continue
        if len(rows) >= 30:
            break
    return rows[:30]


def _csv_numeric_rows(path: Path, title: str) -> list[list[Any]]:
    with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as handle:
        sample = handle.read(4096)
        handle.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        reader = csv.reader(handle, dialect)
        rows = list(islice(reader, settings.DELIVERABLE_MAX_TABLE_ROWS + 1))
    if len(rows) < 2:
        return []
    header = [str(cell).strip() or f"Colonne {index + 1}" for index, cell in enumerate(rows[0])]
    return _aggregate(rows[1:], header, title)


def _xlsx_numeric_rows(path: Path, title: str) -> list[list[Any]]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    rows: list[list[Any]] = []
    try:
        for sheet in workbook.worksheets:
            values = list(
                islice(
                    sheet.iter_rows(values_only=True),
                    settings.DELIVERABLE_MAX_TABLE_ROWS + 1,
                )
            )
            if len(values) < 2:
                continue
            header = [
                str(cell).strip()
                if cell is not None and str(cell).strip()
                else f"Colonne {index + 1}"
                for index, cell in enumerate(values[0])
            ]
            rows.extend(_aggregate(values[1:], header, f"{title} · {sheet.title}"))
            if len(rows) >= 30:
                break
    finally:
        workbook.close()
    return rows


def _aggregate(
    rows: list[Any], header: list[str], source_label: str
) -> list[list[Any]]:
    results: list[list[Any]] = []
    for index in range(min(len(header), 20)):
        numbers: list[float] = []
        valid = True
        for row in rows:
            if index >= len(row):
                continue
            raw = row[index]
            if raw is None or str(raw).strip() == "":
                continue
            number = _to_number(raw)
            if number is None:
                valid = False
                break
            numbers.append(number)
        if not valid or not numbers:
            continue
        total = sum(numbers)
        results.append(
            [
                source_label,
                header[index],
                len(numbers),
                round(total, 6),
                round(total / len(numbers), 6),
                round(min(numbers), 6),
                round(max(numbers), 6),
            ]
        )
    return results


def _to_number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        number = float(value)
        return number if math.isfinite(number) else None
    text = str(value).strip()
    if not text:
        return None
    text = text.replace("\u00a0", "").replace("\u202f", "").replace(" ", "")
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1]
    for token in ("€", "$", "£", "%", "EUR", "USD"):
        text = text.replace(token, "")
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif text.count(",") == 1:
        text = text.replace(",", ".")
    elif "," in text:
        text = text.replace(",", "")
    try:
        number = float(text)
    except ValueError:
        return None
    if not math.isfinite(number):
        return None
    return -number if negative else number
