"""Auth domain services: resolve principals and enforce RBAC."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.enums import UserStatus
from app.core.errors import AppError
from app.models.customer import Customer
from app.models.rbac import RolePermission, UserRole
from app.models.user import User
from app.modules.auth.jwt import VerifiedToken
from app.modules.auth.principal import Principal


class AuthService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def resolve_principal(self, token: VerifiedToken) -> Principal:
        stmt = (
            select(User)
            .where(User.cognito_sub == token.subject)
            .options(
                selectinload(User.roles).selectinload(UserRole.role),
            )
        )
        user = self.session.scalars(stmt).first()
        if user is None:
            raise AppError(
                status_code=401,
                title="Unauthorized",
                detail="Authenticated identity is not provisioned in the application",
            )
        if user.status != UserStatus.ACTIVE.value:
            raise AppError(status_code=403, title="Forbidden", detail="User account is disabled")

        role_ids = [ur.role_id for ur in user.roles]
        roles = {ur.role.code for ur in user.roles if ur.role is not None}

        permissions: set[str] = set()
        if role_ids:
            perm_stmt = (
                select(RolePermission)
                .where(RolePermission.role_id.in_(role_ids))
                .options(selectinload(RolePermission.permission))
            )
            for rp in self.session.scalars(perm_stmt).all():
                if rp.permission is not None:
                    permissions.add(rp.permission.code)

        customer_id: uuid.UUID | None = None
        customer = self.session.scalars(
            select(Customer).where(Customer.user_id == user.id)
        ).first()
        if customer is not None:
            customer_id = customer.id

        return Principal(
            user_id=user.id,
            cognito_sub=user.cognito_sub,
            email=str(user.email),
            full_name=user.full_name,
            is_staff=user.is_staff,
            status=user.status,
            roles=roles,
            permissions=permissions,
            customer_id=customer_id,
        )
