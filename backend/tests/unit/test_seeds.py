"""Unit tests for seed catalog integrity."""

from __future__ import annotations

from app.core.enums import RoleCode
from app.db_seeds import PERMISSIONS, ROLE_PERMISSIONS


def test_all_role_permission_codes_exist() -> None:
    known = {code for code, _ in PERMISSIONS}
    for role, codes in ROLE_PERMISSIONS.items():
        unknown = codes - known
        assert not unknown, f"{role} references unknown permissions: {unknown}"


def test_front_desk_cannot_read_financial_reports() -> None:
    front = ROLE_PERMISSIONS[RoleCode.FRONT_DESK.value]
    assert "reports:financial:read" not in front
    assert "products:cost:read" not in front
    assert "roles:assign" not in front


def test_system_owner_has_every_permission() -> None:
    owner = ROLE_PERMISSIONS[RoleCode.SYSTEM_OWNER.value]
    assert owner == {code for code, _ in PERMISSIONS}
