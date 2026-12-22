import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import ConflictError, UnauthorizedError
from app.core.permissions import Role
from app.core.security import (
    REFRESH_TOKEN_TYPE,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.modules.audit import service as audit_service
from app.modules.auth.models import RefreshToken
from app.modules.auth.schemas import AuthResponse, TokenPair
from app.modules.billing import service as billing_service
from app.modules.organizations.models import Membership, Organization
from app.modules.organizations.service import create_organization
from app.modules.users.models import User


def _issue_tokens(db: Session, user: User) -> TokenPair:
    access_token = create_access_token(str(user.id))
    refresh_token, expires_at = create_refresh_token(str(user.id))
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(refresh_token),
            expires_at=expires_at,
        )
    )
    return TokenPair(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


def register(
    db: Session,
    *,
    email: str,
    password: str,
    full_name: str | None,
    organization_name: str,
) -> AuthResponse:
    normalized_email = email.lower().strip()
    existing = db.execute(select(User).where(User.email == normalized_email)).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("Email is already registered")

    user = User(email=normalized_email, password_hash=hash_password(password), full_name=full_name)
    db.add(user)
    db.flush()

    org = create_organization(db, name=organization_name, owner_id=user.id)
    billing_service.assign_plan(db, organization_id=org.id, plan_code="free")

    audit_service.record(
        db,
        action="auth.register",
        resource_type="user",
        resource_id=str(user.id),
        organization_id=org.id,
        actor_id=user.id,
    )

    tokens = _issue_tokens(db, user)
    db.flush()
    return AuthResponse(
        user_id=user.id,
        organization_id=org.id,
        role=Role.OWNER.value,
        **tokens.model_dump(),
    )


def authenticate(db: Session, *, email: str, password: str) -> User:
    normalized_email = email.lower().strip()
    user = db.execute(select(User).where(User.email == normalized_email)).scalar_one_or_none()
    if user is None or not verify_password(password, user.password_hash):
        raise UnauthorizedError("Incorrect email or password")
    if not user.is_active:
        raise UnauthorizedError("User account is disabled")
    return user


def login(db: Session, *, email: str, password: str) -> AuthResponse:
    user = authenticate(db, email=email, password=password)
    membership = db.execute(
        select(Membership).where(Membership.user_id == user.id).order_by(Membership.created_at)
    ).scalars().first()
    if membership is None:
        raise UnauthorizedError("User has no organization membership")
    tokens = _issue_tokens(db, user)
    audit_service.record(
        db,
        action="auth.login",
        resource_type="user",
        resource_id=str(user.id),
        organization_id=membership.organization_id,
        actor_id=user.id,
    )
    db.flush()
    return AuthResponse(
        user_id=user.id,
        organization_id=membership.organization_id,
        role=membership.role,
        **tokens.model_dump(),
    )


def refresh(db: Session, *, raw_refresh_token: str) -> TokenPair:
    payload = decode_token(raw_refresh_token, expected_type=REFRESH_TOKEN_TYPE)
    token_hash = hash_token(raw_refresh_token)
    stored = db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    ).scalar_one_or_none()
    now = datetime.now(UTC)
    expires_at = stored.expires_at if stored is not None else None
    if expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if (
        stored is None
        or stored.revoked_at is not None
        or expires_at is None
        or expires_at <= now
    ):
        raise UnauthorizedError("Refresh token is invalid or expired")
    if str(stored.user_id) != payload.get("sub"):
        raise UnauthorizedError("Refresh token subject mismatch")

    stored.revoked_at = now
    user = db.get(User, stored.user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("User not found or inactive")

    tokens = _issue_tokens(db, user)
    db.flush()
    return tokens


def logout(db: Session, *, raw_refresh_token: str) -> None:
    token_hash = hash_token(raw_refresh_token)
    stored = db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    ).scalar_one_or_none()
    if stored is not None and stored.revoked_at is None:
        stored.revoked_at = datetime.now(UTC)
        db.flush()


def memberships_for_user(db: Session, user_id: uuid.UUID) -> list[tuple[Organization, Membership]]:
    rows = db.execute(
        select(Organization, Membership)
        .join(Membership, Membership.organization_id == Organization.id)
        .where(Membership.user_id == user_id)
        .order_by(Organization.name)
    ).all()
    return [(org, membership) for org, membership in rows]
