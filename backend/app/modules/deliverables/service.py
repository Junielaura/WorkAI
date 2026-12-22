import re
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.errors import AppError, NotFoundError
from app.modules.deliverables.content import build_content_spec
from app.modules.deliverables.models import (
    Deliverable,
    DeliverableSource,
    DeliverableVersion,
)
from app.modules.deliverables.renderers import (
    FORMAT_EXTENSION,
    FORMAT_MIME,
    render,
)
from app.modules.deliverables.templates import (
    DeliverableTemplate,
    get_template,
)
from app.modules.documents import service as documents_service
from app.modules.documents.models import Document
from app.services.storage import delete_file, save_generated

GENERATOR = "deterministic-v1"


def _jsonable(value: Any) -> Any:
    """Convertit récursivement une spec en structure sérialisable en JSON.

    Les specs portent des UUID (documents, chunks) : les colonnes JSON
    doivent recevoir des chaînes, jamais des objets UUID.
    """
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_jsonable(item) for item in value]
    return value


def list_deliverables(
    db: Session, *, organization_id: uuid.UUID, limit: int = 50
) -> list[Deliverable]:
    return list(
        db.execute(
            select(Deliverable)
            .where(Deliverable.organization_id == organization_id)
            .order_by(Deliverable.updated_at.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )


def get_deliverable(
    db: Session, *, organization_id: uuid.UUID, deliverable_id: uuid.UUID
) -> Deliverable:
    deliverable = db.execute(
        select(Deliverable)
        .options(selectinload(Deliverable.versions))
        .where(
            Deliverable.id == deliverable_id,
            Deliverable.organization_id == organization_id,
        )
    ).scalar_one_or_none()
    if deliverable is None:
        raise NotFoundError("Deliverable not found")
    return deliverable


def get_version(
    deliverable: Deliverable, version_number: int | None = None
) -> DeliverableVersion:
    target = version_number or deliverable.current_version
    for version in deliverable.versions:
        if version.version_number == target:
            return version
    raise NotFoundError("Deliverable version not found")


def create_deliverable(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    title: str,
    template_key: str,
    fmt: str,
    instruction: str | None,
    document_ids: list[uuid.UUID],
) -> Deliverable:
    template = get_template(template_key)
    _validate_format(template, fmt)
    documents = _load_documents(db, organization_id, document_ids)

    clean_title = (title.strip() or template.name)[:255]
    spec = build_content_spec(
        db,
        organization_id=organization_id,
        template=template,
        title=clean_title,
        instruction=_clean_instruction(instruction),
        documents=documents,
    )
    deliverable = Deliverable(
        organization_id=organization_id,
        user_id=user_id,
        title=clean_title,
        template_key=template.key,
        template_version=template.version,
        format=fmt,
        status="draft",
        current_version=0,
        source_document_ids=[str(document.id) for document in documents],
        instruction=_clean_instruction(instruction),
        parameters={"template": template.key, "template_version": template.version},
    )
    db.add(deliverable)
    db.flush()
    _create_version(
        db,
        deliverable,
        template,
        spec,
        fmt=fmt,
        user_id=user_id,
        version_number=1,
        parameters={"mode": "create"},
    )
    return deliverable


def regenerate_deliverable(
    db: Session,
    *,
    deliverable: Deliverable,
    user_id: uuid.UUID,
    section_keys: list[str] | None,
    edits: dict[str, str] | None,
    instruction: str | None,
    title: str | None,
    fmt: str | None,
) -> Deliverable:
    template = get_template(deliverable.template_key)
    current = get_version(deliverable)
    new_format = fmt or deliverable.format
    _validate_format(template, new_format)

    allowed_keys = {section.key for section in template.sections}
    clean_edits = {
        key: value[:20000] for key, value in (edits or {}).items() if value.strip()
    }
    if section_keys is not None:
        unknown = set(section_keys) - allowed_keys
        if unknown:
            raise AppError(f"Sections inconnues : {', '.join(sorted(unknown))}")
        if not section_keys and not clean_edits:
            raise AppError("Sélectionnez au moins une section à régénérer.")
    unknown_edits = set(clean_edits) - allowed_keys
    if unknown_edits:
        raise AppError(f"Sections inconnues : {', '.join(sorted(unknown_edits))}")

    new_instruction = (
        _clean_instruction(instruction) if instruction is not None else deliverable.instruction
    )
    new_title = (title.strip()[:255] if title else deliverable.title)
    documents = _load_documents(
        db,
        deliverable.organization_id,
        [uuid.UUID(item) for item in deliverable.source_document_ids],
    )

    current_spec: dict[str, Any] = current.content_spec or {}
    partial_only = (
        section_keys is not None
        and bool(section_keys)
        and "sources" not in section_keys
        and new_instruction == deliverable.instruction
    )
    if partial_only:
        fresh = build_content_spec(
            db,
            organization_id=deliverable.organization_id,
            template=template,
            title=new_title,
            instruction=new_instruction,
            documents=documents,
            sources_override=current_spec.get("sources") or [],
        )
    else:
        fresh = build_content_spec(
            db,
            organization_id=deliverable.organization_id,
            template=template,
            title=new_title,
            instruction=new_instruction,
            documents=documents,
        )

    merged = _merge_specs(
        current_spec=current_spec,
        fresh=fresh,
        template=template,
        title=new_title,
        instruction=new_instruction,
        section_keys=section_keys,
        edits=clean_edits,
        keep_sources=partial_only,
    )
    version_number = deliverable.current_version + 1
    _create_version(
        db,
        deliverable,
        template,
        merged,
        fmt=new_format,
        user_id=user_id,
        version_number=version_number,
        parameters={
            "mode": "regenerate",
            "section_keys": sorted(section_keys) if section_keys else None,
            "edited_sections": sorted(clean_edits) if clean_edits else None,
        },
    )
    deliverable.title = new_title
    deliverable.instruction = new_instruction
    deliverable.format = new_format
    db.flush()
    return deliverable


def approve_deliverable(
    db: Session, deliverable: Deliverable, *, reviewer_id: uuid.UUID
) -> Deliverable:
    if deliverable.status != "awaiting_approval":
        raise AppError("Ce livrable n'attend pas de validation.")
    version = get_version(deliverable)
    version.status = "approved"
    version.reviewed_by = reviewer_id
    version.reviewed_at = datetime.now(UTC)
    deliverable.status = "approved"
    db.flush()
    return deliverable


def reject_deliverable(
    db: Session, deliverable: Deliverable, *, reviewer_id: uuid.UUID
) -> Deliverable:
    if deliverable.status != "awaiting_approval":
        raise AppError("Ce livrable n'attend pas de validation.")
    version = get_version(deliverable)
    version.status = "rejected"
    version.reviewed_by = reviewer_id
    version.reviewed_at = datetime.now(UTC)
    deliverable.status = "rejected"
    db.flush()
    return deliverable


def delete_deliverable(db: Session, deliverable: Deliverable) -> None:
    for version in deliverable.versions:
        delete_file(version.storage_key)
    db.delete(deliverable)
    db.flush()


def download_name(deliverable: Deliverable, version: DeliverableVersion) -> str:
    base = re.sub(r"[^0-9A-Za-zÀ-ÖØ-öø-ÿ]+", "-", deliverable.title).strip("-")
    base = base[:80] or "livrable"
    return f"{base}-v{version.version_number}{FORMAT_EXTENSION[version.format]}"


def mime_for(fmt: str) -> str:
    return FORMAT_MIME[fmt]


def _validate_format(template: DeliverableTemplate, fmt: str) -> None:
    if fmt not in template.formats:
        raise AppError(
            f"Format '{fmt}' non pris en charge. Formats : {', '.join(template.formats)}"
        )


def _clean_instruction(instruction: str | None) -> str | None:
    if instruction is None:
        return None
    clean = instruction.strip()
    return clean or None


def _load_documents(
    db: Session,
    organization_id: uuid.UUID,
    document_ids: list[uuid.UUID],
) -> list[Document]:
    unique_ids = list(dict.fromkeys(document_ids))
    if not unique_ids:
        raise AppError("Sélectionnez au moins un document source.")
    if len(unique_ids) > settings.DELIVERABLE_MAX_SOURCES:
        raise AppError(
            f"Maximum {settings.DELIVERABLE_MAX_SOURCES} documents sources par livrable."
        )
    documents: list[Document] = []
    for document_id in unique_ids:
        document = documents_service.get_document(db, organization_id, document_id)
        if document.status != "ready":
            raise AppError(f"Le document « {document.title} » n'est pas prêt.")
        documents.append(document)
    return documents


def _create_version(
    db: Session,
    deliverable: Deliverable,
    template: DeliverableTemplate,
    spec: dict[str, Any],
    *,
    fmt: str,
    user_id: uuid.UUID,
    version_number: int,
    parameters: dict[str, Any],
) -> DeliverableVersion:
    content = render(spec, fmt)
    stored = save_generated(
        organization_id=deliverable.organization_id,
        deliverable_id=deliverable.id,
        version_number=version_number,
        extension=FORMAT_EXTENSION[fmt],
        content=content,
    )
    version = DeliverableVersion(
        deliverable=deliverable,
        organization_id=deliverable.organization_id,
        version_number=version_number,
        format=fmt,
        status="draft",
        storage_key=stored.storage_key,
        size_bytes=stored.size_bytes,
        checksum=stored.checksum,
        content_spec=_jsonable(spec),
        generator=GENERATOR,
        provider="deterministic",
        model=GENERATOR,
        parameters=_jsonable(
            {
                **parameters,
                "template": template.key,
                "template_version": template.version,
            }
        ),
        created_by=user_id,
    )
    db.add(version)
    db.flush()

    for item in spec.get("sources", []):
        db.add(
            DeliverableSource(
                deliverable_version_id=version.id,
                organization_id=deliverable.organization_id,
                position=int(item.get("index", 0)),
                document_id=_optional_uuid(item.get("document_id")),
                chunk_id=_optional_uuid(item.get("chunk_id")),
                document_title=str(item.get("document_title", "Document"))[:255],
                version_number=int(item.get("version_number") or 1),
                locator=item.get("locator"),
                page_number=item.get("page_number"),
                sheet_name=item.get("sheet_name"),
                snippet=str(item.get("snippet", "")),
                score=float(item.get("score") or 0.0),
            )
        )
    deliverable.current_version = version_number
    deliverable.status = "awaiting_approval" if template.requires_approval else "draft"
    deliverable.error_message = None
    db.flush()
    return version


def _merge_specs(
    *,
    current_spec: dict[str, Any],
    fresh: dict[str, Any],
    template: DeliverableTemplate,
    title: str,
    instruction: str | None,
    section_keys: list[str] | None,
    edits: dict[str, str],
    keep_sources: bool,
) -> dict[str, Any]:
    current_sections = {
        str(section.get("key")): section
        for section in current_spec.get("sections", [])
        if isinstance(section, dict)
    }
    fresh_sections = {
        str(section.get("key")): section
        for section in fresh.get("sections", [])
        if isinstance(section, dict)
    }
    selected = set(section_keys) if section_keys is not None else None

    merged_sections: list[dict[str, Any]] = []
    for spec in template.sections:
        key = spec.key
        if key in edits:
            base = dict(current_sections.get(key) or fresh_sections.get(key) or {})
            base.update(
                {
                    "key": key,
                    "heading": base.get("heading", spec.heading),
                    "kind": "paragraph",
                    "body": edits[key],
                }
            )
            base.pop("bullets", None)
            base.pop("columns", None)
            base.pop("rows", None)
            merged_sections.append(base)
            continue
        if selected is None or key in selected:
            chosen = fresh_sections.get(key) or current_sections.get(key)
        else:
            chosen = current_sections.get(key) or fresh_sections.get(key)
        if chosen is not None:
            merged_sections.append(dict(chosen))

    sources = (
        current_spec.get("sources", [])
        if keep_sources
        else fresh.get("sources", [])
    )
    return {
        **fresh,
        "title": title,
        "instruction": instruction,
        "sections": merged_sections,
        "sources": sources,
    }


def _optional_uuid(value: Any) -> uuid.UUID | None:
    if not value:
        return None
    try:
        return uuid.UUID(str(value))
    except ValueError:
        return None
