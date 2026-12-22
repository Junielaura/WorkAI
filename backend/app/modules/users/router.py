from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.modules.audit import service as audit_service
from app.modules.auth.service import memberships_for_user
from app.modules.users.models import User
from app.modules.users.schemas import MembershipSummary, MeOut, UserOut, UserUpdate
from app.modules.users.service import update_profile

router = APIRouter()


@router.get("/me", response_model=MeOut)
def read_me(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MeOut:
    memberships = memberships_for_user(db, current_user.id)
    return MeOut(
        user=UserOut.model_validate(current_user),
        memberships=[
            MembershipSummary(
                organization_id=org.id, organization_name=org.name, role=membership.role
            )
            for org, membership in memberships
        ],
    )


@router.patch("/me", response_model=MeOut)
def update_me(
    payload: UserUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MeOut:
    update_profile(db, user=current_user, payload=payload)
    memberships = memberships_for_user(db, current_user.id)
    audit_service.record(
        db,
        action="user.profile.update",
        resource_type="user",
        resource_id=str(current_user.id),
        organization_id=memberships[0][0].id if memberships else None,
        actor_id=current_user.id,
        meta={"fields": sorted(payload.model_fields_set)},
    )
    return MeOut(
        user=UserOut.model_validate(current_user),
        memberships=[
            MembershipSummary(
                organization_id=org.id, organization_name=org.name, role=membership.role
            )
            for org, membership in memberships
        ],
    )
