"""Authenticated principal and authorization helpers."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from app.core.enums import RoleCode, UserStatus
from app.core.errors import AppError


@dataclass(slots=True)
class Principal:
    user_id: uuid.UUID
    cognito_sub: str
    email: str
    full_name: str
    is_staff: bool
    status: str
    roles: set[str] = field(default_factory=set)
    permissions: set[str] = field(default_factory=set)
    customer_id: uuid.UUID | None = None

    def ensure_active(self) -> None:
        if self.status != UserStatus.ACTIVE.value:
            raise AppError(status_code=403, title="Forbidden", detail="User account is disabled")

    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions

    def require_permission(self, permission: str) -> None:
        self.ensure_active()
        if not self.has_permission(permission):
            raise AppError(
                status_code=403,
                title="Forbidden",
                detail="Insufficient permissions",
                extra={"required_permission": permission},
            )

    def require_any_permission(self, *permissions: str) -> None:
        self.ensure_active()
        if not any(self.has_permission(p) for p in permissions):
            raise AppError(
                status_code=403,
                title="Forbidden",
                detail="Insufficient permissions",
                extra={"required_permissions_any": list(permissions)},
            )

    def is_customer_only(self) -> bool:
        return RoleCode.CUSTOMER.value in self.roles and not (
            self.roles & {
                RoleCode.SYSTEM_OWNER.value,
                RoleCode.ADMIN.value,
                RoleCode.FRONT_DESK.value,
                RoleCode.ACCOUNTANT.value,
            }
        )

    def can_access_customer(self, customer_id: uuid.UUID) -> bool:
        """Object-level check: staff with customers:read may access any; customers only self."""
        if self.has_permission("customers:read") and not self.is_customer_only():
            return True
        return self.customer_id is not None and self.customer_id == customer_id

    def require_customer_access(self, customer_id: uuid.UUID) -> None:
        self.ensure_active()
        if not self.can_access_customer(customer_id):
            raise AppError(
                status_code=403,
                title="Forbidden",
                detail="Access to this customer record is denied",
            )
