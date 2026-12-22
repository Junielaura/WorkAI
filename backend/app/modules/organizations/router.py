from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.deps import OrgContext, get_current_user, require_permission
from app.core.errors import NotFoundError
from app.core.permissions import Permission
from app.db.session import get_db
from app.modules.audit import service as audit_service
from app.modules.organizations.schemas import (
    AddMemberRequest,
    CreateOrganizationRequest,
    MemberOut,
    OrganizationOut,
)
from app.modules.organizations.service import (
    add_member,
    create_organization,
    list_for_user,
    list_members,
)
from app.modules.users.models import User

router = APIRouter()


@router.get("", response_model=list[OrganizationOut])
def list_organizations(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[OrganizationOut]:
    return [
        OrganizationOut.model_validate(org) for org, _ in list_for_user(db, current_user.id)
    ]


@router.post("", response_model=OrganizationOut, status_code=status.HTTP_201_CREATED)
def create_organization_endpoint(
    payload: CreateOrganizationRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> OrganizationOut:
    org = create_organization(db, name=payload.name, owner_id=current_user.id)
    audit_service.record(
        db,
        action="organization.create",
        resource_type="organization",
        resource_id=str(org.id),
        organization_id=org.id,
        actor_id=current_user.id,
    )
    return OrganizationOut.model_validate(org)


@router.get("/current", response_model=OrganizationOut)
def read_current_organization(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.ORG_READ))],
) -> OrganizationOut:
    return OrganizationOut.model_validate(ctx.organization)


@router.get("/current/members", response_model=list[MemberOut])
def read_members(
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.MEMBER_READ))],
) -> list[MemberOut]:
    members = list_members(ctx.db, ctx.organization.id)
    return [
        MemberOut(
            user_id=m.user_id,
            email=m.email,
            full_name=m.full_name,
            role=m.role,
            created_at=m.created_at,
        )
        for m in members
    ]


@router.post(
    "/current/members", response_model=MemberOut, status_code=status.HTTP_201_CREATED
)
def add_member_endpoint(
    payload: AddMemberRequest,
    ctx: Annotated[OrgContext, Depends(require_permission(Permission.MEMBER_MANAGE))],
) -> MemberOut:
    from sqlalchemy import select

    user = ctx.db.execute(
        select(User).where(User.email == payload.email.lower().strip())
    ).scalar_one_or_none()
    if user is None:
        raise NotFoundError("No registered user with this email")
    membership = add_member(
        ctx.db, organization_id=ctx.organization.id, user_id=user.id, role=payload.role
    )
    audit_service.record(
        ctx.db,
        action="organization.member.add",
        resource_type="membership",
        resource_id=str(membership.id),
        organization_id=ctx.organization.id,
        actor_id=ctx.user.id,
        meta={"role": payload.role, "target_user_id": str(user.id)},
    )
    return MemberOut(
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=membership.role,
        created_at=membership.created_at,
    )
