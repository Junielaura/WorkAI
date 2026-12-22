import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import FileResponse

from app.core.deps import OrgContext, require_permission
from app.core.permissions import Permission
from app.modules.audit import service as audit_service
from app.modules.deliverables import service
from app.modules.deliverables.schemas import (
    DeliverableCreate,
    DeliverableDetail,
    DeliverablePreview,
    DeliverableRegenerate,
    DeliverableSummary,
    TemplateOut,
    TemplateSectionOut,
)
from app.modules.deliverables.templates import list_templates
from app.services.storage import resolve_path

router = APIRouter()


@router.get("/templates", response_model=list[TemplateOut])
def get_templates(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
) -> list[TemplateOut]:
    return [
        TemplateOut(
            key=template.key,
            name=template.name,
            description=template.description,
            version=template.version,
            formats=list(template.formats),
            requires_approval=template.requires_approval,
            sections=[
                TemplateSectionOut(key=section.key, heading=section.heading, kind=section.kind)
                for section in template.sections
            ],
        )
        for template in list_templates()
    ]


@router.post("", response_model=DeliverableDetail, status_code=status.HTTP_201_CREATED)
def create_deliverable(
    payload: DeliverableCreate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_WRITE))],
) -> DeliverableDetail:
    deliverable = service.create_deliverable(
        ctx.db,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        title=payload.title,
        template_key=payload.template_key,
        fmt=payload.format,
        instruction=payload.instruction,
        document_ids=payload.document_ids,
    )
    audit_service.record(
        ctx.db,
        action="deliverable.create",
        resource_type="deliverable",
        resource_id=str(deliverable.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        meta={"template": deliverable.template_key, "format": deliverable.format},
    )
    return DeliverableDetail.model_validate(deliverable)


@router.get("", response_model=list[DeliverableSummary])
def list_deliverables(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
) -> list[DeliverableSummary]:
    items = service.list_deliverables(ctx.db, organization_id=ctx.organization.id)
    return [DeliverableSummary.model_validate(item) for item in items]


@router.get("/{deliverable_id}", response_model=DeliverableDetail)
def get_deliverable(
    deliverable_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
) -> DeliverableDetail:
    deliverable = service.get_deliverable(
        ctx.db,
        organization_id=ctx.organization.id,
        deliverable_id=deliverable_id,
    )
    return DeliverableDetail.model_validate(deliverable)


@router.get("/{deliverable_id}/preview", response_model=DeliverablePreview)
def preview_deliverable(
    deliverable_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
    version_number: Annotated[int | None, Query()] = None,
) -> DeliverablePreview:
    deliverable = service.get_deliverable(
        ctx.db,
        organization_id=ctx.organization.id,
        deliverable_id=deliverable_id,
    )
    version = service.get_version(deliverable, version_number)
    return DeliverablePreview(
        deliverable_id=deliverable.id,
        title=deliverable.title,
        template_key=deliverable.template_key,
        template_version=deliverable.template_version,
        format=version.format,
        version_number=version.version_number,
        version_status=version.status,
        spec=version.content_spec,
    )


@router.get("/{deliverable_id}/download")
def download_deliverable(
    deliverable_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_READ))],
    version_number: Annotated[int | None, Query()] = None,
) -> FileResponse:
    deliverable = service.get_deliverable(
        ctx.db,
        organization_id=ctx.organization.id,
        deliverable_id=deliverable_id,
    )
    version = service.get_version(deliverable, version_number)
    path = resolve_path(version.storage_key)
    return FileResponse(
        path,
        media_type=service.mime_for(version.format),
        filename=service.download_name(deliverable, version),
    )


@router.post("/{deliverable_id}/regenerate", response_model=DeliverableDetail)
def regenerate_deliverable(
    deliverable_id: uuid.UUID,
    payload: DeliverableRegenerate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_WRITE))],
) -> DeliverableDetail:
    deliverable = service.get_deliverable(
        ctx.db,
        organization_id=ctx.organization.id,
        deliverable_id=deliverable_id,
    )
    service.regenerate_deliverable(
        ctx.db,
        deliverable=deliverable,
        user_id=ctx.user.id,
        section_keys=payload.section_keys,
        edits=payload.edits,
        instruction=payload.instruction,
        title=payload.title,
        fmt=payload.format,
    )
    audit_service.record(
        ctx.db,
        action="deliverable.regenerate",
        resource_type="deliverable",
        resource_id=str(deliverable.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        meta={
            "version": deliverable.current_version,
            "sections": payload.section_keys,
            "edited": sorted(payload.edits) if payload.edits else None,
        },
    )
    return DeliverableDetail.model_validate(deliverable)


@router.post("/{deliverable_id}/approve", response_model=DeliverableDetail)
def approve_deliverable(
    deliverable_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_VALIDATE))],
) -> DeliverableDetail:
    deliverable = service.get_deliverable(
        ctx.db,
        organization_id=ctx.organization.id,
        deliverable_id=deliverable_id,
    )
    service.approve_deliverable(ctx.db, deliverable, reviewer_id=ctx.user.id)
    audit_service.record(
        ctx.db,
        action="deliverable.approve",
        resource_type="deliverable",
        resource_id=str(deliverable.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return DeliverableDetail.model_validate(deliverable)


@router.post("/{deliverable_id}/reject", response_model=DeliverableDetail)
def reject_deliverable(
    deliverable_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.REPORT_VALIDATE))],
) -> DeliverableDetail:
    deliverable = service.get_deliverable(
        ctx.db,
        organization_id=ctx.organization.id,
        deliverable_id=deliverable_id,
    )
    service.reject_deliverable(ctx.db, deliverable, reviewer_id=ctx.user.id)
    audit_service.record(
        ctx.db,
        action="deliverable.reject",
        resource_type="deliverable",
        resource_id=str(deliverable.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    return DeliverableDetail.model_validate(deliverable)


@router.delete("/{deliverable_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_deliverable(
    deliverable_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.DOCUMENT_WRITE))],
) -> None:
    deliverable = service.get_deliverable(
        ctx.db,
        organization_id=ctx.organization.id,
        deliverable_id=deliverable_id,
    )
    audit_service.record(
        ctx.db,
        action="deliverable.delete",
        resource_type="deliverable",
        resource_id=str(deliverable.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
    )
    service.delete_deliverable(ctx.db, deliverable)
