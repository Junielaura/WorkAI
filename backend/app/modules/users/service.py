from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.modules.users.models import User
from app.modules.users.schemas import UserUpdate


def update_profile(db: Session, *, user: User, payload: UserUpdate) -> User:
    changes = payload.model_dump(exclude_unset=True)

    if "email" in changes:
        normalized_email = str(changes["email"]).strip().lower()
        existing = db.execute(
            select(User).where(User.email == normalized_email, User.id != user.id)
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError("Email is already in use")
        user.email = normalized_email

    if "full_name" in changes:
        user.full_name = changes["full_name"]

    db.flush()
    return user
