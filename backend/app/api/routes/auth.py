"""Authentication endpoints (`/api/v1/auth`):
- Citizen registration (`FR-01.1`)
- Login for citizens & municipal personnel (`FR-01.2`, `FR-01.5`)
- Token refresh (`FR-01.3`)
- Logout (`FR-01.2`)
"""

import uuid
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.core.security import create_token, decode_token, hash_password, verify_password
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.auth import (
    CitizenRegisterRequest,
    LoginRequest,
    MessageResponse,
    RefreshTokenRequest,
    TokenPairResponse,
)
from app.schemas.user import UserProfileOut

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _build_token_pair(user: User) -> TokenPairResponse:
    """Create both access and refresh JWTs alongside the user's safe profile DTO."""
    access_token = create_token(
        subject=user.id,
        token_type="access",
        extra_claims={"role": user.role.value},
    )
    refresh_token = create_token(
        subject=user.id,
        token_type="refresh",
    )
    return TokenPairResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=UserProfileOut.model_validate(user),
    )


@router.post(
    "/register",
    response_model=TokenPairResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new citizen account (FR-01.1)",
)
def register_citizen(
    payload: CitizenRegisterRequest,
    db: Annotated[Session, Depends(get_db)],
) -> TokenPairResponse:
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    citizen = User(
        full_name=payload.full_name,
        email=payload.email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        role=UserRole.CITIZEN,
        department_id=None,
        is_active=True,
    )
    db.add(citizen)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        ) from exc

    db.refresh(citizen)
    return _build_token_pair(citizen)


@router.post(
    "/login",
    response_model=TokenPairResponse,
    summary="Log in with email and password (FR-01.2, FR-01.5)",
)
def login(
    payload: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
) -> TokenPairResponse:
    user = db.scalar(
        select(User)
        .options(joinedload(User.department))
        .where(User.email == payload.email)
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This user account has been deactivated.",
        )

    return _build_token_pair(user)


@router.post(
    "/refresh",
    response_model=TokenPairResponse,
    summary="Exchange a valid refresh token for a new access/refresh token pair",
)
def refresh_tokens(
    payload: RefreshTokenRequest,
    db: Annotated[Session, Depends(get_db)],
) -> TokenPairResponse:
    try:
        decoded = decode_token(payload.refresh_token)
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if decoded.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type. A refresh token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_id = uuid.UUID(str(decoded.get("sub")))
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed user identifier in refresh token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.scalar(
        select(User)
        .options(joinedload(User.department))
        .where(User.id == user_id)
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This user account has been deactivated.",
        )

    return _build_token_pair(user)


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Log out the current authenticated user (FR-01.2)",
)
def logout(
    _current_user: Annotated[User, Depends(get_current_user)],
) -> MessageResponse:
    return MessageResponse(
        message="Logged out successfully. Client tokens should now be cleared."
    )
