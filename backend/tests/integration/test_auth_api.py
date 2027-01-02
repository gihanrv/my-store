"""Integration tests for authentication and authorization API."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import reset_settings_cache
from app.core.db import reset_engine
from app.core.enums import RoleCode
from app.modules.auth.jwt import reset_token_verifier
from tests.helpers_auth import (
    TEST_AUDIENCE,
    TEST_ISSUER,
    TEST_SECRET,
    make_session,
    mint_token,
    provision_user,
)

pytestmark = pytest.mark.integration


@pytest.fixture()
def auth_client(migrated_engine: Engine, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("AUTH_MODE", "test")
    monkeypatch.setenv("ENVIRONMENT", "local")
    monkeypatch.setenv("AUTH_TEST_SECRET", TEST_SECRET)
    monkeypatch.setenv("AUTH_TEST_ISSUER", TEST_ISSUER)
    monkeypatch.setenv("AUTH_TEST_AUDIENCE", TEST_AUDIENCE)
    monkeypatch.setenv("DATABASE_URL", str(migrated_engine.url))
    monkeypatch.setenv("ORIGIN_VERIFY_ENFORCED", "false")

    reset_settings_cache()
    reset_token_verifier()
    reset_engine()

    from app.api.deps import get_db
    from app.main import create_app

    app = create_app()

    def _override_db() -> Iterator[Session]:
        session = make_session(migrated_engine)
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    reset_settings_cache()
    reset_token_verifier()
    reset_engine()


def test_health_unauthenticated(auth_client: TestClient) -> None:
    response = auth_client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_me_missing_token(auth_client: TestClient) -> None:
    response = auth_client.get("/v1/me")
    assert response.status_code == 401


def test_me_invalid_token(auth_client: TestClient) -> None:
    response = auth_client.get("/v1/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert response.status_code == 401


def test_me_unprovisioned_identity(auth_client: TestClient) -> None:
    token = mint_token(sub="unknown-sub")
    response = auth_client.get("/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert "not provisioned" in response.json()["detail"].lower()


def test_me_returns_roles_and_permissions(
    auth_client: TestClient, migrated_engine: Engine
) -> None:
    session = make_session(migrated_engine)
    _, sub = provision_user(session, role_code=RoleCode.ADMIN.value)
    session.close()

    token = mint_token(sub=sub)
    response = auth_client.get("/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert RoleCode.ADMIN.value in body["roles"]
    assert "customers:write" in body["permissions"]
    assert "roles:assign" not in body["permissions"]


def test_front_desk_denied_financial_report(
    auth_client: TestClient, migrated_engine: Engine
) -> None:
    session = make_session(migrated_engine)
    _, sub = provision_user(session, role_code=RoleCode.FRONT_DESK.value)
    session.close()

    token = mint_token(sub=sub)
    response = auth_client.get(
        "/v1/reports/financial/summary",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_accountant_allowed_financial_report(
    auth_client: TestClient, migrated_engine: Engine
) -> None:
    session = make_session(migrated_engine)
    _, sub = provision_user(session, role_code=RoleCode.ACCOUNTANT.value)
    session.close()

    token = mint_token(sub=sub)
    response = auth_client.get(
        "/v1/reports/financial/summary",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200


def test_front_desk_cannot_generate_auth_code(
    auth_client: TestClient, migrated_engine: Engine
) -> None:
    session = make_session(migrated_engine)
    _, sub = provision_user(session, role_code=RoleCode.FRONT_DESK.value)
    session.close()

    token = mint_token(sub=sub)
    response = auth_client.post(
        "/v1/authorization-codes",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "purpose": "DISCOUNT",
            "expires_at": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
            "max_percent": "10.00",
        },
    )
    assert response.status_code == 403


def test_admin_can_generate_auth_code(
    auth_client: TestClient, migrated_engine: Engine
) -> None:
    session = make_session(migrated_engine)
    _, sub = provision_user(session, role_code=RoleCode.ADMIN.value)
    session.close()

    token = mint_token(sub=sub)
    response = auth_client.post(
        "/v1/authorization-codes",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "purpose": "REFUND",
            "expires_at": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
            "max_amount": "5000.00",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["purpose"] == "REFUND"
    assert "code" in body and len(body["code"]) >= 8

    listed = auth_client.get(
        "/v1/authorization-codes",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert listed.status_code == 200
    assert any(item["id"] == body["id"] for item in listed.json())
    # plaintext must never appear in list metadata
    assert all("code" not in item for item in listed.json())


def test_expired_token_rejected(auth_client: TestClient, migrated_engine: Engine) -> None:
    session = make_session(migrated_engine)
    _, sub = provision_user(session, role_code=RoleCode.ADMIN.value)
    session.close()

    token = mint_token(sub=sub, expires_in=-30)
    response = auth_client.get("/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert "expired" in response.json()["detail"].lower()


def test_auth_code_redeem_is_single_use(migrated_engine: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_MODE", "test")
    monkeypatch.setenv("ENVIRONMENT", "local")
    reset_settings_cache()

    from app.core.errors import AppError
    from app.modules.auth.codes import AuthorizationCodeService
    from app.modules.auth.jwt import VerifiedToken
    from app.modules.auth.service import AuthService

    session = make_session(migrated_engine)
    _, sub = provision_user(session, role_code=RoleCode.ADMIN.value)
    principal = AuthService(session).resolve_principal(
        VerifiedToken(subject=sub, claims={"sub": sub}, token_use="access")
    )
    service = AuthorizationCodeService(session)
    row, plaintext = service.create(
        principal=principal,
        purpose="DISCOUNT",
        expires_at=datetime.now(UTC) + timedelta(hours=1),
        max_amount=Decimal("1000.00"),
        max_percent=None,
    )
    target_id = row.id
    service.redeem(
        principal=principal,
        plaintext_code=plaintext,
        purpose="DISCOUNT",
        amount=Decimal("250.00"),
        for_type="sale",
        for_id=target_id,
    )
    session.commit()

    with pytest.raises(AppError) as exc:
        service.redeem(
            principal=principal,
            plaintext_code=plaintext,
            purpose="DISCOUNT",
            amount=Decimal("250.00"),
            for_type="sale",
            for_id=target_id,
        )
    assert exc.value.status_code == 403
    session.rollback()
    session.close()
