"""Integration tests for invoice generation, download, and access control."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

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
def api(
    migrated_engine: Engine, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Iterator[TestClient]:
    monkeypatch.setenv("AUTH_MODE", "test")
    monkeypatch.setenv("ENVIRONMENT", "local")
    monkeypatch.setenv("AUTH_TEST_SECRET", TEST_SECRET)
    monkeypatch.setenv("AUTH_TEST_ISSUER", TEST_ISSUER)
    monkeypatch.setenv("AUTH_TEST_AUDIENCE", TEST_AUDIENCE)
    monkeypatch.setenv("DATABASE_URL", str(migrated_engine.url))
    monkeypatch.setenv("ORIGIN_VERIFY_ENFORCED", "false")
    monkeypatch.setenv("STORAGE_MODE", "local")
    monkeypatch.setenv("EMAIL_MODE", "log")
    monkeypatch.setenv("QUEUE_MODE", "sync")
    monkeypatch.setenv("INVOICE_LOCAL_DIR", str(tmp_path / "invoices"))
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


def _headers(api: TestClient, engine: Engine, role: str, **provision_kwargs: object) -> dict[str, str]:
    session = make_session(engine)
    _, sub = provision_user(session, role_code=role, **provision_kwargs)
    session.close()
    return {"Authorization": f"Bearer {mint_token(sub=sub)}"}


def _seed_sale(api: TestClient, admin: dict[str, str], desk: dict[str, str]) -> dict[str, str]:
    category = api.post("/v1/categories", headers=admin, json={"name": f"Svc-{uuid4().hex[:6]}"})
    assert category.status_code == 200
    service = api.post(
        "/v1/products",
        headers=admin,
        json={
            "sku": f"SRV-{uuid4().hex[:6]}",
            "name": "Reiki Healing 30min",
            "category_id": category.json()["id"],
            "unit_type": "SERVICE",
            "purchase_cost": "0.00",
            "selling_price": "3500.00",
            "duration_minutes": 30,
        },
    )
    assert service.status_code == 200, service.text
    customer = api.post(
        "/v1/customers",
        headers=desk,
        json={
            "full_name": "Invoice Buyer",
            "email": f"buyer-{uuid4().hex[:6]}@example.com",
            "phone": "0770001111",
        },
    )
    assert customer.status_code == 200, customer.text
    sale = api.post(
        "/v1/sales/finalize",
        headers={**desk, "Idempotency-Key": str(uuid4())},
        json={
            "customer_id": customer.json()["id"],
            "lines": [{"product_id": service.json()["id"], "quantity_units": 1}],
            "payments": [{"method": "CASH", "amount": "3500.00"}],
        },
    )
    assert sale.status_code == 200, sale.text
    return {
        "sale_id": sale.json()["id"],
        "invoice_id": sale.json()["invoice_id"],
        "invoice_number": sale.json()["invoice_number"],
        "customer_id": customer.json()["id"],
    }


def test_finalize_generates_pdf_and_email(api: TestClient, migrated_engine: Engine) -> None:
    admin = _headers(api, migrated_engine, RoleCode.ADMIN.value)
    desk = _headers(api, migrated_engine, RoleCode.FRONT_DESK.value)
    ids = _seed_sale(api, admin, desk)

    invoice = api.get(f"/v1/invoices/{ids['invoice_id']}", headers=desk)
    assert invoice.status_code == 200, invoice.text
    body = invoice.json()
    assert body["invoice_number"] == ids["invoice_number"]
    assert body["pdf_available"] is True
    assert body["status"] == "EMAIL_SENT"
    assert body["email_status"] == "SENT"

    download = api.get(f"/v1/invoices/{ids['invoice_id']}/download", headers=desk)
    assert download.status_code == 200, download.text
    url = download.json()["download_url"]
    assert url.startswith("/v1/invoices/files/")

    pdf = api.get(url, headers=desk)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"].startswith("application/pdf")
    assert pdf.content.startswith(b"%PDF")


def test_customer_cannot_read_other_invoice(api: TestClient, migrated_engine: Engine) -> None:
    admin = _headers(api, migrated_engine, RoleCode.ADMIN.value)
    desk = _headers(api, migrated_engine, RoleCode.FRONT_DESK.value)
    ids = _seed_sale(api, admin, desk)

    session = make_session(migrated_engine)
    _, sub = provision_user(
        session,
        role_code=RoleCode.CUSTOMER.value,
        email=f"other-{uuid4().hex[:6]}@example.com",
        with_customer=True,
    )
    session.close()
    other = {"Authorization": f"Bearer {mint_token(sub=sub)}"}
    denied = api.get(f"/v1/invoices/{ids['invoice_id']}", headers=other)
    assert denied.status_code == 403


def test_front_desk_cannot_resend_but_admin_can(api: TestClient, migrated_engine: Engine) -> None:
    admin = _headers(api, migrated_engine, RoleCode.ADMIN.value)
    desk = _headers(api, migrated_engine, RoleCode.FRONT_DESK.value)
    ids = _seed_sale(api, admin, desk)

    denied = api.post(f"/v1/invoices/{ids['invoice_id']}/resend-email", headers=desk)
    assert denied.status_code == 403

    resent = api.post(f"/v1/invoices/{ids['invoice_id']}/resend-email", headers=admin)
    assert resent.status_code == 200, resent.text
    assert resent.json()["status"] == "EMAIL_SENT"
    assert resent.json()["notification_status"] == "SENT"
