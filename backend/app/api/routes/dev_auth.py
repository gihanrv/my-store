"""Local/test-only staff bootstrap and token minting for the SPA."""

from __future__ import annotations

import time
import uuid

import jwt
from fastapi import APIRouter
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select

from app.api.deps import DbSession
from app.core.config import get_settings
from app.core.enums import RoleCode, UserStatus
from app.core.errors import AppError
from app.models.base import new_uuid
from app.models.rbac import Role, UserRole
from app.models.user import User

router = APIRouter(prefix="/v1/dev", tags=["dev"])


class DevBootstrapRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=200)
    role: str = Field(pattern="^(SYSTEM_OWNER|ADMIN|FRONT_DESK|ACCOUNTANT)$")


class DevLoginRequest(BaseModel):
    email: EmailStr


class DevAuthResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    user_id: uuid.UUID
    email: str
    full_name: str
    roles: list[str]


def _ensure_dev_mode() -> None:
    settings = get_settings()
    if settings.auth_mode != "test" or settings.environment.lower() not in {"local", "test"}:
        raise AppError(
            status_code=404,
            title="Not Found",
            detail="Dev auth is only available in local test mode",
        )


def _mint(sub: str) -> str:
    settings = get_settings()
    now = int(time.time())
    payload = {
        "sub": sub,
        "iss": settings.auth_test_issuer,
        "aud": settings.auth_test_audience,
        "iat": now,
        "exp": now + 60 * 60 * 12,
        "token_use": "access",
    }
    return jwt.encode(payload, settings.auth_test_secret, algorithm="HS256")


def _roles_for(session: DbSession, user_id: uuid.UUID) -> list[str]:
    rows = session.scalars(
        select(Role.code)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id)
    ).all()
    return sorted(rows)


@router.post("/bootstrap", response_model=DevAuthResponse)
def bootstrap_staff(body: DevBootstrapRequest, session: DbSession) -> DevAuthResponse:
    _ensure_dev_mode()
    existing = session.scalars(select(User).where(User.email == str(body.email).lower())).first()
    if existing is not None:
        raise AppError(status_code=409, title="Conflict", detail="User already exists — use /v1/dev/login")

    role = session.scalars(select(Role).where(Role.code == body.role)).first()
    if role is None:
        raise AppError(status_code=422, title="Validation Error", detail="Unknown role")

    cognito_sub = f"local-{uuid.uuid4()}"
    user = User(
        id=new_uuid(),
        cognito_sub=cognito_sub,
        email=str(body.email).lower(),
        full_name=body.full_name.strip(),
        status=UserStatus.ACTIVE.value,
        is_staff=True,
    )
    session.add(user)
    session.flush()
    session.add(UserRole(user_id=user.id, role_id=role.id))
    session.flush()
    return DevAuthResponse(
        access_token=_mint(cognito_sub),
        user_id=user.id,
        email=str(user.email),
        full_name=user.full_name,
        roles=[body.role],
    )


@router.post("/login", response_model=DevAuthResponse)
def login_staff(body: DevLoginRequest, session: DbSession) -> DevAuthResponse:
    _ensure_dev_mode()
    user = session.scalars(select(User).where(User.email == str(body.email).lower())).first()
    if user is None or user.status != UserStatus.ACTIVE.value:
        raise AppError(status_code=401, title="Unauthorized", detail="Unknown or inactive user")
    roles = _roles_for(session, user.id)
    if not roles or RoleCode.CUSTOMER.value in roles and len(roles) == 1:
        raise AppError(status_code=403, title="Forbidden", detail="Staff role required for this login")
    return DevAuthResponse(
        access_token=_mint(user.cognito_sub),
        user_id=user.id,
        email=str(user.email),
        full_name=user.full_name,
        roles=roles,
    )
