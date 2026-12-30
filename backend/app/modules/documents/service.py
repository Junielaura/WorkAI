import logging
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import cast, delete, func, or_, select
from sqlalchemy.orm import Session
from starlette.datastructures import UploadFile

from app.ai import guards
from app.ai.embeddings import embed_query, embed_texts
from app.core.config import settings
from app.core.errors import AppError, ConflictError, NotFoundError, QuotaExceededError
from app.modules.billing import credits as credits_service
from app.modules.documents.models import (
    Collection,
    Document,
    DocumentChunk,
    DocumentVersion,
)
from app.services.classification import DOCUMENT_TYPES, classify
from app.services.extraction import chunk_text, extract_blocks
from app.services.storage import delete_file, resolve_path, save_upload

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Collections
# ---------------------------------------------------------------------------


def create_collection(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    name: str,
    description: str | None,
) -> Collection:
    clean_name = name.strip()
    existing = db.execute(
        select(Collection).where(
            Collection.organization_id == organization_id,
            func.lower(Collection.name) == clean_name.lower(),
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("A collection with this name already exists")

    collection = Collection(
        organization_id=organization_id,
        name=clean_name,
        description=description,
        created_by=user_id,
    )
    db.add(collection)
    db.flush()
    return collection


def list_collections(db: Session, organization_id: uuid.UUID) -> list[Collection]:
    return list(
        db.execute(
            select(Collection)
            .where(Collection.organization_id == organization_id)
            .order_by(Collection.name)
        )
        .scalars()
        .all()
    )


def get_collection(
    db: Session, organization_id: uuid.UUID, collection_id: uuid.UUID
) -> Collection:
    collection = db.get(Collection, collection_id)
    if collection is None or collection.organization_id != organization_id:
        raise NotFoundError("Collection not found")
    return collection


def delete_collection(
    db: Session, organization_id: uuid.UUID, collection_id: uuid.UUID
) -> None:
    collection = get_collection(db, organization_id, collection_id)
    db.delete(collection)
    db.flush()


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------


def get_document(
    db: Session, organization_id: uuid.UUID, document_id: uuid.UUID
) -> Document:
    document = db.get(Document, document_id)
    if document is None or document.organization_id != organization_id:
        raise NotFoundError("Document not found")
    return document


def list_documents(
    db: Session,
    organization_id: uuid.UUID,
    *,
    status: str | None = None,
    collection_id: uuid.UUID | None = None,
    query: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[Document], int]:
    filters = [Document.organization_id == organization_id]
    if status:
        filters.append(Document.status == status)
    if collection_id:
        filters.append(Document.collection_id == collection_id)
    if query:
        pattern = f"%{_escape_like(query.strip().lower())}%"
        filters.append(
            func.lower(Document.title).like(pattern, escape="\\")
            | func.lower(Document.source_filename).like(pattern, escape="\\")
        )

    total = db.execute(
        select(func.count()).select_from(Document).where(*filters)
    ).scalar_one()
    items = list(
        db.execute(
            select(Document)
            .where(*filters)
            .order_by(Document.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    return items, int(total)


def create_document(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    upload: UploadFile,
    title: str | None = None,
    collection_id: uuid.UUID | None = None,
    process: bool = True,
) -> Document:
    from app.modules.billing import quotas

    if collection_id is not None:
        get_collection(db, organization_id, collection_id)
    quotas.check_quota(db, organization_id, "documents", 1)

    document_id = uuid.uuid4()
    version_id = uuid.uuid4()
    stored = save_upload(
        upload,
        organization_id=organization_id,
        document_id=document_id,
        version_id=version_id,
    )
    try:
        quotas.check_quota(
            db, organization_id, "storage_bytes", stored.size_bytes
        )
    except Exception:
        delete_file(stored.storage_key)
        raise
    source_filename = Path(upload.filename or f"document{stored.extension}").name
    clean_title = (title or Path(source_filename).stem).strip()[:255] or "Document"

    document = Document(
        id=document_id,
        organization_id=organization_id,
        collection_id=collection_id,
        title=clean_title,
        source_filename=source_filename,
        mime_type=stored.mime_type,
        extension=stored.extension,
        size_bytes=stored.size_bytes,
        checksum=stored.checksum,
        storage_key=stored.storage_key,
        status="received",
        uploaded_by=user_id,
    )
    version = DocumentVersion(
        id=version_id,
        document_id=document_id,
        version_number=1,
        storage_key=stored.storage_key,
        size_bytes=stored.size_bytes,
        mime_type=stored.mime_type,
        checksum=stored.checksum,
        status="received",
        created_by=user_id,
    )
    db.add_all([document, version])
    db.flush()
    if process:
        process_version(db, document, version)
    return document


def add_version(
    db: Session,
    *,
    document: Document,
    user_id: uuid.UUID,
    upload: UploadFile,
    process: bool = True,
) -> Document:
    from app.modules.billing import quotas

    current_max = db.execute(
        select(func.max(DocumentVersion.version_number)).where(
            DocumentVersion.document_id == document.id
        )
    ).scalar()
    version_id = uuid.uuid4()
    stored = save_upload(
        upload,
        organization_id=document.organization_id,
        document_id=document.id,
        version_id=version_id,
    )
    try:
        quotas.check_quota(
            db,
            document.organization_id,
            "storage_bytes",
            stored.size_bytes,
        )
    except Exception:
        delete_file(stored.storage_key)
        raise
    version = DocumentVersion(
        id=version_id,
        document_id=document.id,
        version_number=int(current_max or 0) + 1,
        storage_key=stored.storage_key,
        size_bytes=stored.size_bytes,
        mime_type=stored.mime_type,
        checksum=stored.checksum,
        status="received",
        created_by=user_id,
    )
    db.add(version)
    db.flush()

    document.source_filename = Path(
        upload.filename or f"document{stored.extension}"
    ).name
    document.mime_type = stored.mime_type
    document.extension = stored.extension
    document.size_bytes = stored.size_bytes
    document.checksum = stored.checksum
    document.storage_key = stored.storage_key
    document.status = "received"
    document.error_message = None
    if process:
        process_version(db, document, version)
    return document


def delete_document(db: Session, document: Document) -> None:
    storage_keys = [version.storage_key for version in document.versions]
    storage_keys.append(document.storage_key)
    db.delete(document)
    db.flush()
    for key in set(storage_keys):
        delete_file(key)


def latest_version(db: Session, document: Document) -> DocumentVersion | None:
    return (
        db.execute(
            select(DocumentVersion)
            .where(DocumentVersion.document_id == document.id)
            .order_by(DocumentVersion.version_number.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )


def reindex(db: Session, document: Document) -> Document:
    version = latest_version(db, document)
    if version is None:
        raise AppError("Document has no version to index")
    process_version(db, document, version)
    return document


def process_version_by_ids(
    db: Session, document_id: uuid.UUID, version_id: uuid.UUID
) -> None:
    document = db.get(Document, document_id)
    version = db.get(DocumentVersion, version_id)
    if document is None or version is None or version.document_id != document.id:
        return
    process_version(db, document, version)


def process_version(db: Session, document: Document, version: DocumentVersion) -> None:
    try:
        with guards.document_processing_slot(str(document.organization_id)):
            _process_version(db, document, version)
    except Exception as exc:  # noqa: BLE001 - concurrency guard reports a failed job
        from app.core.errors import ConcurrencyLimitError

        if isinstance(exc, ConcurrencyLimitError):
            _mark_failed(db, document, version, exc)
            return
        raise


def _estimate_ocr_pages(path: Path, extension: str) -> int:
    if extension == ".pdf":
        try:
            import fitz

            with fitz.open(str(path)) as document:
                return len(document)
        except Exception:  # noqa: BLE001 - extraction will report corrupt files
            return 0
    if extension in {".png", ".jpg", ".jpeg"}:
        return 1
    return 0


def _processing_cost_eur(ocr_pages: int = 0) -> float:
    return (
        settings.PROCESSING_COST_PER_DOCUMENT_EUR
        + max(ocr_pages, 0) * settings.OCR_COST_PER_PAGE_EUR
    )


def _count_ocr_pages(blocks: list[Any]) -> int:
    return len(
        {
            block.page_number
            for block in blocks
            if getattr(block, "from_ocr", False)
            and block.page_number is not None
        }
    ) + sum(
        1
        for block in blocks
        if getattr(block, "from_ocr", False) and block.page_number is None
    )


def _process_version(db: Session, document: Document, version: DocumentVersion) -> None:
    document.status = "validating"
    version.status = "validating"
    document.error_message = None
    db.flush()

    try:
        path = resolve_path(version.storage_key)
    except Exception as exc:  # noqa: BLE001 - surfaced on the document
        _mark_failed(db, document, version, exc)
        return

    meta = {"document_id": str(document.id), "version_id": str(version.id)}
    estimated_ocr_pages = _estimate_ocr_pages(path, document.extension)
    try:
        reservation = credits_service.reserve_usage_credits(
            db,
            organization_id=document.organization_id,
            cost_eur=_processing_cost_eur(estimated_ocr_pages),
            operation="documents.process",
            provider="internal",
            model="pipeline",
            metadata=meta,
        )
    except QuotaExceededError as exc:
        _mark_failed(db, document, version, exc)
        return

    try:
        blocks = extract_blocks(path, document.extension)
    except Exception as exc:  # noqa: BLE001 - surfaced on the document
        credits_service.release_llm_reservation(db, reservation)
        _mark_failed(db, document, version, exc)
        return

    document.status = "processing"
    version.status = "processing"
    db.flush()

    entries: list[dict[str, Any]] = []
    for block in blocks:
        for piece in chunk_text(block.text):
            entries.append(
                {
                    "content": piece,
                    "page_number": block.page_number,
                    "sheet_name": block.sheet_name,
                    "locator": block.locator,
                }
            )

    if not entries:
        credits_service.release_llm_reservation(db, reservation)
        _mark_failed(db, document, version, AppError("No extractable text found"))
        return

    try:
        _settle_processing_usage(db, document, version, blocks, reservation)
    except QuotaExceededError as exc:
        _mark_failed(db, document, version, exc)
        return

    raw_text = "\n".join(entry["content"] for entry in entries)
    result = classify(raw_text, document.source_filename, document.extension)
    document.document_type = result.document_type
    document.classification_confidence = result.confidence
    document.classified_at = datetime.now(UTC)

    document.status = "indexing"
    version.status = "indexing"
    db.flush()

    contents = [entry["content"] for entry in entries]
    embeddings = embed_texts(contents)

    db.execute(delete(DocumentChunk).where(DocumentChunk.version_id == version.id))
    db.flush()

    for index, entry in enumerate(entries, start=1):
        embedding = embeddings[index - 1] if embeddings is not None else None
        db.add(
            DocumentChunk(
                organization_id=document.organization_id,
                document_id=document.id,
                version_id=version.id,
                chunk_index=index,
                content=entry["content"],
                page_number=entry["page_number"],
                sheet_name=entry["sheet_name"],
                locator=entry["locator"],
                token_count=max(1, len(entry["content"]) // 4),
                embedding=embedding,
            )
        )

    if version.version_number > 1:
        db.execute(
            delete(DocumentChunk).where(
                DocumentChunk.document_id == document.id,
                DocumentChunk.version_id != version.id,
            )
        )

    now = datetime.now(UTC)
    document.chunk_count = len(entries)
    if embeddings is not None:
        document.embedding_status = "ready"
    elif not settings.EMBEDDINGS_ENABLED:
        document.embedding_status = "disabled"
    else:
        document.embedding_status = "failed"
    document.status = "ready"
    document.processed_at = now
    version.status = "ready"
    version.processed_at = now
    db.flush()


def _settle_processing_usage(
    db: Session,
    document: Document,
    version: DocumentVersion,
    blocks: list[Any],
    reservation: Any,
) -> None:
    ocr_pages = _count_ocr_pages(blocks)
    ocr_cost = ocr_pages * settings.OCR_COST_PER_PAGE_EUR
    processing_cost = settings.PROCESSING_COST_PER_DOCUMENT_EUR
    meta = {"document_id": str(document.id), "version_id": str(version.id)}
    settled_credits = credits_service.settle_llm_reservation(
        db,
        reservation,
        actual_cost_eur=ocr_cost + processing_cost,
        reason="documents.process",
        user_id=version.created_by,
        meta=meta,
        kind="processing_charge",
    )
    ocr_credits = (
        min(credits_service.credits_for_cost(ocr_cost), settled_credits)
        if ocr_pages > 0
        else 0
    )
    processing_credits = max(settled_credits - ocr_credits, 0)
    if ocr_pages > 0:
        credits_service.record_usage_event(
            db,
            organization_id=document.organization_id,
            user_id=version.created_by,
            operation="documents.ocr",
            category="ocr",
            provider="local",
            model="tesseract",
            quantity=ocr_pages,
            unit="pages",
            cost_eur=ocr_cost,
            credits_charged=ocr_credits,
        )
    credits_service.record_usage_event(
        db,
        organization_id=document.organization_id,
        user_id=version.created_by,
        operation="documents.process",
        category="processing",
        provider="internal",
        model="pipeline",
        quantity=1,
        unit="documents",
        cost_eur=processing_cost,
        credits_charged=processing_credits,
    )

def update_classification(
    db: Session, document: Document, *, document_type: str
) -> Document:
    if document_type not in DOCUMENT_TYPES:
        raise AppError("Type de document inconnu.")
    document.document_type = document_type
    document.classification_confidence = 1.0
    document.classified_at = datetime.now(UTC)
    db.flush()
    return document


def cancel_document(db: Session, document: Document) -> Document:
    if document.status not in {"received", "validating", "processing", "indexing"}:
        raise AppError("Ce document ne peut plus être annulé.")
    version = latest_version(db, document)
    db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))
    document.status = "cancelled"
    document.chunk_count = 0
    document.error_message = "Traitement annulé par l'utilisateur."
    if version is not None:
        version.status = "cancelled"
    db.flush()
    return document


def retry_document(db: Session, document: Document) -> Document:
    if document.status not in {"failed", "cancelled"}:
        raise AppError("Seul un document en échec ou annulé peut être relancé.")
    version = latest_version(db, document)
    if version is None:
        raise AppError("Aucune version à retraiter.")
    process_version(db, document, version)
    return document


def _mark_failed(
    db: Session,
    document: Document,
    version: DocumentVersion,
    exc: Exception,
) -> None:
    logger.warning(
        "Document processing failed",
        extra={"document_id": str(document.id), "error": str(exc)},
    )
    db.execute(delete(DocumentChunk).where(DocumentChunk.version_id == version.id))
    document.status = "failed"
    document.embedding_status = "pending"
    document.chunk_count = 0
    document.error_message = str(exc)[:1000]
    version.status = "failed"
    db.flush()


# ---------------------------------------------------------------------------
# Chunks and search
# ---------------------------------------------------------------------------


def list_chunks(
    db: Session,
    document: Document,
    *,
    version_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[DocumentChunk], int]:
    if version_id is None:
        version = latest_version(db, document)
        if version is None:
            return [], 0
        version_id = version.id

    filters = [
        DocumentChunk.document_id == document.id,
        DocumentChunk.version_id == version_id,
    ]
    total = db.execute(
        select(func.count()).select_from(DocumentChunk).where(*filters)
    ).scalar_one()
    items = list(
        db.execute(
            select(DocumentChunk)
            .where(*filters)
            .order_by(DocumentChunk.chunk_index)
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    return items, int(total)


def search_chunks(
    db: Session,
    *,
    organization_id: uuid.UUID,
    query: str,
    limit: int = 10,
    document_id: uuid.UUID | None = None,
    document_ids: list[uuid.UUID] | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    text = query.strip()
    if not text:
        return "lexical", []

    vector = embed_query(text)
    dialect = db.get_bind().dialect.name
    if vector is not None and dialect == "postgresql":
        return "vector", _vector_search(
            db,
            organization_id=organization_id,
            vector=vector,
            limit=limit,
            document_id=document_id,
            document_ids=document_ids,
        )

    return "lexical", _lexical_search(
        db,
        organization_id=organization_id,
        text=text,
        limit=limit,
        document_id=document_id,
        document_ids=document_ids,
    )


def _vector_search(
    db: Session,
    *,
    organization_id: uuid.UUID,
    vector: list[float],
    limit: int,
    document_id: uuid.UUID | None,
    document_ids: list[uuid.UUID] | None,
) -> list[dict[str, Any]]:
    distance = cast(
        DocumentChunk.embedding, Vector(settings.EMBEDDING_DIM)
    ).cosine_distance(vector)
    statement = (
        select(DocumentChunk, Document, DocumentVersion, distance.label("distance"))
        .join(Document, Document.id == DocumentChunk.document_id)
        .join(DocumentVersion, DocumentVersion.id == DocumentChunk.version_id)
        .where(
            DocumentChunk.organization_id == organization_id,
            Document.status == "ready",
            DocumentChunk.embedding.is_not(None),
        )
        .order_by(distance)
        .limit(limit)
    )
    if document_id is not None:
        statement = statement.where(Document.id == document_id)
    if document_ids:
        statement = statement.where(Document.id.in_(document_ids))

    rows = db.execute(statement).all()
    results: list[dict[str, Any]] = []
    for chunk, document, version, raw_distance in rows:
        score = max(0.0, 1.0 - float(raw_distance))
        results.append(_serialize_result(chunk, document, version, score))
    return results


def _lexical_search(
    db: Session,
    *,
    organization_id: uuid.UUID,
    text: str,
    limit: int,
    document_id: uuid.UUID | None,
    document_ids: list[uuid.UUID] | None,
) -> list[dict[str, Any]]:
    terms = re.findall(r"[\wÀ-ÖØ-öø-ÿ]{2,}", text.lower())[:8] or [text.lower()]
    conditions = [
        func.lower(DocumentChunk.content).like(
            f"%{_escape_like(term)}%", escape="\\"
        )
        for term in terms
    ]

    statement = (
        select(DocumentChunk, Document, DocumentVersion)
        .join(Document, Document.id == DocumentChunk.document_id)
        .join(DocumentVersion, DocumentVersion.id == DocumentChunk.version_id)
        .where(
            DocumentChunk.organization_id == organization_id,
            Document.status == "ready",
            or_(*conditions),
        )
        .limit(200)
    )
    if document_id is not None:
        statement = statement.where(Document.id == document_id)
    if document_ids:
        statement = statement.where(Document.id.in_(document_ids))

    scored: list[tuple[int, DocumentChunk, Document, DocumentVersion]] = []
    for chunk, document, version in db.execute(statement).all():
        lowered = chunk.content.lower()
        score = sum(lowered.count(term) for term in terms)
        if score > 0:
            scored.append((score, chunk, document, version))

    scored.sort(key=lambda row: row[0], reverse=True)
    return [
        _serialize_result(chunk, document, version, float(score))
        for score, chunk, document, version in scored[:limit]
    ]


def _serialize_result(
    chunk: DocumentChunk,
    document: Document,
    version: DocumentVersion,
    score: float,
) -> dict[str, Any]:
    return {
        "chunk_id": chunk.id,
        "document_id": document.id,
        "document_title": document.title,
        "version_number": version.version_number,
        "content": chunk.content,
        "page_number": chunk.page_number,
        "sheet_name": chunk.sheet_name,
        "locator": chunk.locator,
        "score": score,
    }


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
