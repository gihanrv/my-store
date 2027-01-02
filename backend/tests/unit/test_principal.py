"""Unit tests for RBAC principal helpers."""

from __future__ import annotations

import uuid

import pytest

from app.core.enums import RoleCode, UserStatus
from app.core.errors import AppError
from app.modules.auth.principal import Principal


def _principal(**overrides: object) -> Principal:
    data = {
        "user_id": uuid.uuid4(),
        "cognito_sub": "sub",
        "email": "a@b.com",
        "full_name": "A",
        "is_staff": True,
        "status": UserStatus.ACTIVE.value,
        "roles": {RoleCode.FRONT_DESK.value},
        "permissions": {"customers:read", "sales:write"},
        "customer_id": None,
    }
    data.update(overrides)
    return Principal(**data)  # type: ignore[arg-type]


def test_require_permission_denies_by_default() -> None:
    principal = _principal()
    with pytest.raises(AppError) as exc:
        principal.require_permission("reports:financial:read")
    assert exc.value.status_code == 403


def test_disabled_user_cannot_use_permissions() -> None:
    principal = _principal(status=UserStatus.DISABLED.value, permissions={"audit:read"})
    with pytest.raises(AppError) as exc:
        principal.require_permission("audit:read")
    assert exc.value.status_code == 403


def test_customer_object_level_access() -> None:
    customer_id = uuid.uuid4()
    other_id = uuid.uuid4()
    customer = _principal(
        is_staff=False,
        roles={RoleCode.CUSTOMER.value},
        permissions={"customers:read", "invoices:read"},
        customer_id=customer_id,
    )
    assert customer.can_access_customer(customer_id) is True
    with pytest.raises(AppError):
        customer.require_customer_access(other_id)


def test_staff_with_customers_read_can_access_any_customer() -> None:
    staff = _principal(permissions={"customers:read"}, roles={RoleCode.FRONT_DESK.value})
    assert staff.can_access_customer(uuid.uuid4()) is True
