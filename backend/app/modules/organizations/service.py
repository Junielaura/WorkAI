import re
import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, NotFoundError
from app.core.permissions import Role
from app.modules.organizations.models import Membership, Organization
from app.modules.users.models import User


def slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "org"
    return f"{base}-{uuid.uuid4().hex[:8]}"


def create_organization(db: Session, *, name: str, owner_id: uuid.UUID) -> Organization:
    org = Organization(name=name, slug=slugify(name))
    db.add(org)
    db.flush()
    membership = Membership(user_id=owner_id, organization_id=org.id, role=Role.OWNER.value)
    db.add(membership)
    db.flush()
    return org


def list_for_user(db: Session, user_id: uuid.UUID) -> list[tuple[Organization, Membership]]:
    rows = db.execute(
        select(Organization, Membership)
        .join(Membership, Membership.organization_id == Organization.id)
        .where(Membership.user_id == user_id)
        .order_by(Organization.name)
    ).all()
    return [(org, membership) for org, membership in rows]


@dataclass
class MemberRow:
    user_id: uuid.UUID
    email: str
    full_name: str | None
    role: str
    created_at: datetime


def list_members(db: Session, organization_id: uuid.UUID) -> list[MemberRow]:
    rows = db.execute(
        select(Membership, User)
        .join(User, User.id == Membership.user_id)
        .where(Membership.organization_id == organization_id)
        .order_by(Membership.created_at)
    ).all()
    return [
        MemberRow(
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=membership.role,
            created_at=membership.created_at,
        )
        for membership, user in rows
    ]


def add_member(
    db: Session, *, organization_id: uuid.UUID, user_id: uuid.UUID, role: str
) -> Membership:
    try:
        Role(role)
    except ValueError as exc:
        raise AppError(f"Unknown role: {role}") from exc
    existing = db.execute(
        select(Membership).where(
            Membership.organization_id == organization_id, Membership.user_id == user_id
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("User is already a member of this organization")
    from app.modules.billing import quotas

    quotas.check_quota(db, organization_id, "members", 1)
    membership = Membership(user_id=user_id, organization_id=organization_id, role=role)
    db.add(membership)
    db.flush()
    return membership


def get_organization(db: Session, organization_id: uuid.UUID) -> Organization:
    org = db.get(Organization, organization_id)
    if org is None:
        raise NotFoundError("Organization not found")
    return org
