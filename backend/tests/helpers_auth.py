"""Auth test helpers."""

from __future__ import annotations

import time
import uuid
from typing import Any

import jwt
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.enums import RoleCode, UserStatus
from app.models.base import new_uuid
from app.models.customer import Customer
from app.models.rbac import Role, UserRole
from app.models.user import User

TEST_SECRET = "phase3-test-secret-must-be-32b-min!"
TEST_ISSUER = "https://phase3-test-issuer/"
TEST_AUDIENCE = "phase3-test-client"


def mint_token(*, sub: str, expires_in: int = 300, **extra: Any) -> str:
    now = int(time.time())
    payload: dict[str, Any] = {
        "sub": sub,
        "iss": TEST_ISSUER,
        "aud": TEST_AUDIENCE,
        "iat": now,
        "exp": now + expires_in,
        "token_use": "access",
    }
    payload.update(extra)
    return jwt.encode(payload, TEST_SECRET, algorithm="HS256")


def make_session(engine: Engine) -> Session:
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    return factory()


def provision_user(
    session: Session,
    *,
    role_code: str,
    email: str | None = None,
    with_customer: bool = False,
) -> tuple[User, str]:
    cognito_sub = f"sub-{uuid.uuid4()}"
    user = User(
        id=new_uuid(),
        cognito_sub=cognito_sub,
        email=email or f"{cognito_sub}@example.com",
        full_name=f"User {role_code}",
        status=UserStatus.ACTIVE.value,
        is_staff=role_code != RoleCode.CUSTOMER.value,
    )
    session.add(user)
    session.flush()

    role = session.scalars(select(Role).where(Role.code == role_code)).one()
    session.add(UserRole(user_id=user.id, role_id=role.id))

    if with_customer:
        session.add(
            Customer(
                id=new_uuid(),
                customer_number=f"C-{user.id.hex[:8]}",
                full_name=user.full_name,
                email=str(user.email),
                status="ACTIVE",
                user_id=user.id,
            )
        )
    session.commit()
    session.refresh(user)
    return user, cognito_sub
