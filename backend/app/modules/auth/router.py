from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.schemas import (
    AuthResponse,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
)
from app.modules.auth.service import login, logout, refresh, register

router = APIRouter()


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register_endpoint(
    payload: RegisterRequest, db: Annotated[Session, Depends(get_db)]
) -> AuthResponse:
    return register(
        db,
        email=str(payload.email),
        password=payload.password,
        full_name=payload.full_name,
        organization_name=payload.organization_name,
    )


@router.post("/login", response_model=AuthResponse)
def login_endpoint(payload: LoginRequest, db: Annotated[Session, Depends(get_db)]) -> AuthResponse:
    return login(db, email=str(payload.email), password=payload.password)


@router.post("/refresh", response_model=TokenPair)
def refresh_endpoint(payload: RefreshRequest, db: Annotated[Session, Depends(get_db)]) -> TokenPair:
    return refresh(db, raw_refresh_token=payload.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout_endpoint(payload: LogoutRequest, db: Annotated[Session, Depends(get_db)]) -> None:
    logout(db, raw_refresh_token=payload.refresh_token)
