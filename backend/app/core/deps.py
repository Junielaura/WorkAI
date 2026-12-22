import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, ForbiddenError, UnauthorizedError
from app.core.permissions import Permission, role_has_permission
from app.core.security import ACCESS_TOKEN_TYPE, decode_token
from app.db.session import get_db
from app.modules.organizations.models import Membership, Organization
from app.modules.users.models import User

_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    if credentials is None:
        raise UnauthorizedError("Missing authentication credentials")
    payload = decode_token(credentials.credentials, expected_type=ACCESS_TOKEN_TYPE)
    try:
        user_id = uuid.UUID(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise UnauthorizedError("Invalid token subject") from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("User not found or inactive")
    return user


@dataclass
class OrgContext:
    user: User
    organization: Organization
    membership: Membership
    db: Session

    @property
    def role(self) -> str:
        return self.membership.role


def get_org_context(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    x_organization_id: Annotated[str | None, Header(alias="X-Organization-Id")] = None,
) -> OrgContext:
    memberships = (
        db.execute(select(Membership).where(Membership.user_id == user.id)).scalars().all()
    )
    if not memberships:
        raise ForbiddenError("No organization membership")

    if x_organization_id:
        try:
            org_id = uuid.UUID(x_organization_id)
        except ValueError as exc:
            raise AppError("Invalid X-Organization-Id header") from exc
        membership = next((m for m in memberships if m.organization_id == org_id), None)
        if membership is None:
            raise ForbiddenError("You are not a member of this organization")
    elif len(memberships) == 1:
        membership = memberships[0]
    else:
        raise AppError("X-Organization-Id header is required when multiple organizations exist")

    organization = db.get(Organization, membership.organization_id)
    if organization is None or organization.status != "active":
        raise ForbiddenError("Organization is not active")
    return OrgContext(user=user, organization=organization, membership=membership, db=db)


def require_permission(permission: Permission):
    def dependency(ctx: Annotated[OrgContext, Depends(get_org_context)]) -> OrgContext:
        if not role_has_permission(ctx.role, permission):
            raise ForbiddenError(f"Missing permission: {permission.value}")
        return ctx

    return dependency
