import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import FileResponse

from app.core.config import settings
from app.core.deps import OrgContext, require_permission
from app.core.permissions import Permission
from app.modules.audit import service as audit_service
from app.modules.documents import service
from app.modules.documents.schemas import (
    ChunkListResponse,
    ChunkOut,
    CollectionCreate,
    CollectionOut,
    DocumentClassificationUpdate,
    DocumentListResponse,
    DocumentOut,
    DocumentVersionOut,
    SearchRequest,
    SearchResponse,
    SearchResult,
)
from app.services.storage import resolve_path

router = APIRouter()
collections_router = APIRouter()


# ---------------------------------------------------------------------------
# Collections
# ---------------------------------------------------------------------------


@collections_router.get("", response_model=list[CollectionOut])
def list_collections(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
) -> list[CollectionOut]:
    collections = service.list_collections(ctx.db, ctx.organization.id)
    return [CollectionOut.model_validate(item) for item in collections]


@collections_router.post(
    "", response_model=CollectionOut, status_code=status.HTTP_201_CREATED
)
def create_collection(
    payload: CollectionCreate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_WRITE))],
) -> CollectionOut:
    collection = service.create_collection(
        ctx.db,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        name=payload.name,
        description=payload.description,
    )
    audit_service.record(
        ctx.db,
        action="collection.create",
        resource_type="collection",
        resource_id=str(collection.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return CollectionOut.model_validate(collection)


@collections_router.delete(
    "/{collection_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_collection(
    collection_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_WRITE))],
) -> None:
    service.delete_collection(ctx.db, ctx.organization.id, collection_id)
    audit_service.record(
        ctx.db,
        action="collection.delete",
        resource_type="collection",
        resource_id=str(collection_id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def upload_document(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_WRITE))],
    file: Annotated[UploadFile, File()],
    title: Annotated[str | None, Form()] = None,
    collection_id: Annotated[uuid.UUID | None, Form()] = None,
) -> DocumentOut:
    inline = settings.DOCUMENT_PROCESSING_MODE != "celery"
    document = service.create_document(
        ctx.db,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        upload=file,
        title=title,
        collection_id=collection_id,
        process=inline,
    )

    if not inline:
        ctx.db.commit()
        version = service.latest_version(ctx.db, document)
        if version is not None:
            try:
                from app.modules.documents.tasks import process_document

                process_document.delay(str(document.id), str(version.id))
            except Exception:  # noqa: BLE001 - broker unavailable: degrade to inline
                service.process_version_by_ids(ctx.db, document.id, version.id)
                ctx.db.commit()

    audit_service.record(
        ctx.db,
        action="document.upload",
        resource_type="document",
        resource_id=str(document.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        meta={"status": document.status, "filename": document.source_filename},
    )
    return DocumentOut.model_validate(document)


@router.get("", response_model=DocumentListResponse)
def list_documents(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    collection_id: Annotated[uuid.UUID | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DocumentListResponse:
    items, total = service.list_documents(
        ctx.db,
        ctx.organization.id,
        status=status_filter,
        collection_id=collection_id,
        query=q,
        limit=limit,
        offset=offset,
    )
    return DocumentListResponse(
        items=[DocumentOut.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/search", response_model=SearchResponse)
def search_documents(
    payload: SearchRequest,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
) -> SearchResponse:
    mode, raw_results = service.search_chunks(
        ctx.db,
        organization_id=ctx.organization.id,
        query=payload.query,
        limit=payload.limit,
        document_id=payload.document_id,
    )
    return SearchResponse(
        query=payload.query,
        mode=mode,
        results=[SearchResult(**item) for item in raw_results],
    )


@router.get("/{document_id}", response_model=DocumentOut)
def read_document(
    document_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
) -> DocumentOut:
    document = service.get_document(ctx.db, ctx.organization.id, document_id)
    return DocumentOut.model_validate(document)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_WRITE))],
) -> None:
    document = service.get_document(ctx.db, ctx.organization.id, document_id)
    service.delete_document(ctx.db, document)
    audit_service.record(
        ctx.db,
        action="document.delete",
        resource_type="document",
        resource_id=str(document_id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )


@router.patch("/{document_id}/classification", response_model=DocumentOut)
def update_document_classification(
    document_id: uuid.UUID,
    payload: DocumentClassificationUpdate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_WRITE))],
) -> DocumentOut:
    document = service.get_document(ctx.db, ctx.organization.id, document_id)
    service.update_classification(
        ctx.db, document, document_type=payload.document_type
    )
    audit_service.record(
        ctx.db,
        action="document.classification.update",
        resource_type="document",
        resource_id=str(document_id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        meta={"document_type": payload.document_type},
    )
    return DocumentOut.model_validate(document)


@router.post("/{document_id}/cancel", response_model=DocumentOut)
def cancel_document(
    document_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_WRITE))],
) -> DocumentOut:
    document = service.get_document(ctx.db, ctx.organization.id, document_id)
    service.cancel_document(ctx.db, document)
    audit_service.record(
        ctx.db,
        action="document.cancel",
        resource_type="document",
        resource_id=str(document_id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return DocumentOut.model_validate(document)


@router.post("/{document_id}/retry", response_model=DocumentOut)
def retry_document(
    document_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_WRITE))],
) -> DocumentOut:
    document = service.get_document(ctx.db, ctx.organization.id, document_id)
    service.retry_document(ctx.db, document)
    audit_service.record(
        ctx.db,
        action="document.retry",
        resource_type="document",
        resource_id=str(document_id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return DocumentOut.model_validate(document)


@router.get("/{document_id}/versions", response_model=list[DocumentVersionOut])
def list_versions(
    document_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
) -> list[DocumentVersionOut]:
    document = service.get_document(ctx.db, ctx.organization.id, document_id)
    return [DocumentVersionOut.model_validate(item) for item in document.versions]


@router.post(
    "/{document_id}/versions",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
)
def add_version(
    document_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_WRITE))],
    file: Annotated[UploadFile, File()],
) -> DocumentOut:
    document = service.get_document(ctx.db, ctx.organization.id, document_id)
    inline = settings.DOCUMENT_PROCESSING_MODE != "celery"
    updated = service.add_version(
        ctx.db,
        document=document,
        user_id=ctx.user.id,
        upload=file,
        process=inline,
    )
    audit_service.record(
        ctx.db,
        action="document.version.add",
        resource_type="document",
        resource_id=str(document_id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return DocumentOut.model_validate(updated)


@router.post("/{document_id}/reindex", response_model=DocumentOut)
def reindex_document(
    document_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_WRITE))],
) -> DocumentOut:
    document = service.get_document(ctx.db, ctx.organization.id, document_id)
    updated = service.reindex(ctx.db, document)
    audit_service.record(
        ctx.db,
        action="document.reindex",
        resource_type="document",
        resource_id=str(document_id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return DocumentOut.model_validate(updated)


@router.get("/{document_id}/chunks", response_model=ChunkListResponse)
def list_document_chunks(
    document_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
    version_id: Annotated[uuid.UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ChunkListResponse:
    document = service.get_document(ctx.db, ctx.organization.id, document_id)
    items, total = service.list_chunks(
        ctx.db, document, version_id=version_id, limit=limit, offset=offset
    )
    return ChunkListResponse(
        items=[ChunkOut.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{document_id}/download")
def download_document(
    document_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
) -> FileResponse:
    document = service.get_document(ctx.db, ctx.organization.id, document_id)
    path = resolve_path(document.storage_key)
    return FileResponse(
        path,
        media_type=document.mime_type,
        filename=document.source_filename,
    )
