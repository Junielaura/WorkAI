import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import OrgContext, get_current_user, require_permission
from app.core.errors import ForbiddenError
from app.core.permissions import Permission
from app.db.session import get_db
from app.modules.marketplace import service
from app.modules.marketplace.schemas import (
    MarketplaceInstallationOut,
    MarketplaceListingCreate,
    MarketplaceListingOut,
    MarketplaceListingUpdate,
    MarketplaceRejectRequest,
)
from app.modules.users.models import User
from app.modules.workflows.schemas import WorkflowOut

router = APIRouter()


def require_platform_moderator(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    if not (user.is_platform_admin or user.is_superuser):
        raise ForbiddenError("Platform moderator access required")
    return user


@router.get("", response_model=list[MarketplaceListingOut])
def list_catalog(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_READ))],
    q: str | None = Query(default=None),
    category: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[MarketplaceListingOut]:
    listings = service.list_published_listings(
        ctx.db, q=q, category=category, limit=limit, offset=offset
    )
    return [MarketplaceListingOut.model_validate(item) for item in listings]


@router.get("/installations", response_model=list[MarketplaceInstallationOut])
def list_installations(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_READ))],
) -> list[MarketplaceInstallationOut]:
    installations = service.list_installations(
        ctx.db, organization_id=ctx.organization.id
    )
    return [MarketplaceInstallationOut.model_validate(item) for item in installations]


@router.get("/listings", response_model=list[MarketplaceListingOut])
def list_own_listings(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_READ))],
    status: str | None = Query(default=None),
    q: str | None = Query(default=None),
) -> list[MarketplaceListingOut]:
    listings = service.list_organization_listings(
        ctx.db,
        organization_id=ctx.organization.id,
        status=status,
        q=q,
    )
    return [MarketplaceListingOut.model_validate(item) for item in listings]


@router.post("/listings", response_model=MarketplaceListingOut, status_code=201)
def create_listing(
    payload: MarketplaceListingCreate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> MarketplaceListingOut:
    listing = service.create_listing(
        ctx.db,
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        data=payload.model_dump(),
    )
    return MarketplaceListingOut.model_validate(listing)


@router.get("/listings/{listing_id}", response_model=MarketplaceListingOut)
def get_listing(
    listing_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_READ))],
) -> MarketplaceListingOut:
    listing = service.get_visible_listing(
        ctx.db,
        organization_id=ctx.organization.id,
        listing_id=listing_id,
    )
    return MarketplaceListingOut.model_validate(listing)


@router.patch("/listings/{listing_id}", response_model=MarketplaceListingOut)
def update_listing(
    listing_id: uuid.UUID,
    payload: MarketplaceListingUpdate,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> MarketplaceListingOut:
    listing = service.update_listing(
        ctx.db,
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        listing_id=listing_id,
        data=payload.model_dump(exclude_unset=True),
    )
    return MarketplaceListingOut.model_validate(listing)


@router.post(
    "/listings/{listing_id}/submit", response_model=MarketplaceListingOut
)
def submit_listing(
    listing_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> MarketplaceListingOut:
    listing = service.submit_listing(
        ctx.db,
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        listing_id=listing_id,
    )
    return MarketplaceListingOut.model_validate(listing)


@router.post(
    "/listings/{listing_id}/publish", response_model=MarketplaceListingOut
)
def publish_listing(
    listing_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> MarketplaceListingOut:
    listing = service.publish_listing(
        ctx.db,
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        listing_id=listing_id,
    )
    return MarketplaceListingOut.model_validate(listing)


@router.post(
    "/listings/{listing_id}/withdraw", response_model=MarketplaceListingOut
)
def withdraw_listing(
    listing_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> MarketplaceListingOut:
    listing = service.withdraw_listing(
        ctx.db,
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        listing_id=listing_id,
    )
    return MarketplaceListingOut.model_validate(listing)


@router.post(
    "/listings/{listing_id}/new-version", response_model=MarketplaceListingOut, status_code=201
)
def create_new_version(
    listing_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> MarketplaceListingOut:
    listing = service.create_new_version(
        ctx.db,
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        listing_id=listing_id,
    )
    return MarketplaceListingOut.model_validate(listing)


@router.get("/moderation/queue", response_model=list[MarketplaceListingOut])
def moderation_queue(
    moderator: Annotated[User, Depends(require_platform_moderator)],
    db: Annotated[Session, Depends(get_db)],
    status: str | None = Query(default="pending"),
    q: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[MarketplaceListingOut]:
    listings = service.list_moderation_queue(
        db, status=status, q=q, limit=limit, offset=offset
    )
    return [MarketplaceListingOut.model_validate(item) for item in listings]


@router.post(
    "/moderation/{listing_id}/approve", response_model=MarketplaceListingOut
)
def approve_listing(
    listing_id: uuid.UUID,
    moderator: Annotated[User, Depends(require_platform_moderator)],
    db: Annotated[Session, Depends(get_db)],
) -> MarketplaceListingOut:
    listing = service.approve_listing(
        db, listing_id=listing_id, moderator_id=moderator.id
    )
    return MarketplaceListingOut.model_validate(listing)


@router.post(
    "/moderation/{listing_id}/reject", response_model=MarketplaceListingOut
)
def reject_listing(
    listing_id: uuid.UUID,
    payload: MarketplaceRejectRequest,
    moderator: Annotated[User, Depends(require_platform_moderator)],
    db: Annotated[Session, Depends(get_db)],
) -> MarketplaceListingOut:
    listing = service.reject_listing(
        db,
        listing_id=listing_id,
        moderator_id=moderator.id,
        reason=payload.reason,
    )
    return MarketplaceListingOut.model_validate(listing)


@router.post(
    "/{listing_id}/install", response_model=WorkflowOut, status_code=201
)
def install_listing(
    listing_id: uuid.UUID,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.WORKFLOW_WRITE))],
) -> WorkflowOut:
    workflow = service.install_listing(
        ctx.db,
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        listing_id=listing_id,
    )
    return WorkflowOut.model_validate(workflow)
