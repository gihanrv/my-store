"""Local/test-only staff bootstrap and login."""

from __future__ import annotations

from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import reset_settings_cache
from app.core.db import reset_engine
from app.modules.auth.jwt import reset_token_verifier
from tests.helpers_auth import TEST_AUDIENCE, TEST_ISSUER, TEST_SECRET, make_session

pytestmark = pytest.mark.integration


@pytest.fixture()
def api(migrated_engine: Engine, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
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


def test_bootstrap_and_login_roundtrip(api: TestClient) -> None:
    email = f"desk-{uuid4().hex[:6]}@cerridwenhealing.com"
    boot = api.post(
        "/v1/dev/bootstrap",
        json={"email": email, "full_name": "Desk User", "role": "FRONT_DESK"},
    )
    assert boot.status_code == 200, boot.text
    token = boot.json()["access_token"]
    me = api.get("/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert "sales:write" in me.json()["permissions"]

    login = api.post("/v1/dev/login", json={"email": email})
    assert login.status_code == 200
    me2 = api.get("/v1/me", headers={"Authorization": f"Bearer {login.json()['access_token']}"})
    assert me2.status_code == 200
    assert me2.json()["email"] == email
