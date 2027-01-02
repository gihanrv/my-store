"""Integration tests for expenses, reports, and payment reconciliation."""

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


def _headers(engine: Engine, role: str) -> dict[str, str]:
    session = make_session(engine)
    _, sub = provision_user(session, role_code=role)
    session.close()
    return {"Authorization": f"Bearer {mint_token(sub=sub)}"}


def _seed_completed_sale(api: TestClient, admin: dict[str, str], desk: dict[str, str]) -> dict[str, str]:
    category = api.post("/v1/categories", headers=admin, json={"name": f"Acc-{uuid4().hex[:6]}"})
    assert category.status_code == 200
    product = api.post(
        "/v1/products",
        headers=admin,
        json={
            "sku": f"ACC-{uuid4().hex[:6]}",
            "name": "Accounting Bead",
            "category_id": category.json()["id"],
            "unit_type": "UNIT_BASED",
            "purchase_cost": "10.00",
            "selling_price": "100.00",
            "stock_on_hand_units": 50,
        },
    )
    assert product.status_code == 200, product.text
    customer = api.post(
        "/v1/customers",
        headers=desk,
        json={"full_name": "Report Buyer", "email": f"acct-{uuid4().hex[:6]}@example.com"},
    )
    assert customer.status_code == 200
    sale = api.post(
        "/v1/sales/finalize",
        headers={**desk, "Idempotency-Key": str(uuid4())},
        json={
            "customer_id": customer.json()["id"],
            "lines": [{"product_id": product.json()["id"], "quantity_units": 2}],
            "payments": [{"method": "CASH", "amount": "200.00"}],
        },
    )
    assert sale.status_code == 200, sale.text
    return {
        "sale_id": sale.json()["id"],
        "payment_id": sale.json()["payments"][0]["id"],
        "total": sale.json()["total"],
    }


def test_accountant_daily_report_and_front_desk_denied(
    api: TestClient, migrated_engine: Engine
) -> None:
    admin = _headers(migrated_engine, RoleCode.ADMIN.value)
    desk = _headers(migrated_engine, RoleCode.FRONT_DESK.value)
    accountant = _headers(migrated_engine, RoleCode.ACCOUNTANT.value)
    _seed_completed_sale(api, admin, desk)

    summary = api.get("/v1/reports/financial/summary", headers=accountant)
    assert summary.status_code == 200, summary.text
    assert summary.json()["period_type"] == "daily"
    day = summary.json()["local_start_date"]

    denied = api.get("/v1/reports/daily", headers=desk, params={"date": day})
    assert denied.status_code == 403

    report = api.get("/v1/reports/daily", headers=accountant, params={"date": day})
    assert report.status_code == 200, report.text
    body = report.json()
    assert body["sales_gross"] == "200.00"
    assert body["sales_count"] == 1
    assert body["payments_total"] == "200.00"
    assert body["net_operational"] == "200.00"
    assert "not audited" in body["disclaimer"].lower()


def test_expenses_and_net_operational(api: TestClient, migrated_engine: Engine) -> None:
    admin = _headers(migrated_engine, RoleCode.ADMIN.value)
    desk = _headers(migrated_engine, RoleCode.FRONT_DESK.value)
    accountant = _headers(migrated_engine, RoleCode.ACCOUNTANT.value)
    _seed_completed_sale(api, admin, desk)

    summary = api.get("/v1/reports/financial/summary", headers=accountant)
    assert summary.status_code == 200
    day = summary.json()["local_start_date"]
    before = api.get("/v1/reports/daily", headers=accountant, params={"date": day}).json()

    expense = api.post(
        "/v1/expenses",
        headers=accountant,
        json={
            "amount": "50.00",
            "category": f"Supplies-{uuid4().hex[:6]}",
            "incurred_on": day,
            "notes": "Packaging",
        },
    )
    assert expense.status_code == 200, expense.text
    assert expense.json()["amount"] == "50.00"

    listed = api.get("/v1/expenses", headers=accountant)
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1

    report = api.get("/v1/reports/daily", headers=accountant, params={"date": day}).json()
    assert report["expenses_total"] == f"{float(before['expenses_total']) + 50:.2f}"
    assert report["net_operational"] == f"{float(before['net_operational']) - 50:.2f}"

    export = api.get(
        "/v1/reports/export",
        headers=accountant,
        params={"period": "daily", "date": day},
    )
    assert export.status_code == 200
    assert "net_operational" in export.text
    assert report["sales_gross"] in export.text


def test_reconcile_payments_status_only(api: TestClient, migrated_engine: Engine) -> None:
    admin = _headers(migrated_engine, RoleCode.ADMIN.value)
    desk = _headers(migrated_engine, RoleCode.FRONT_DESK.value)
    accountant = _headers(migrated_engine, RoleCode.ACCOUNTANT.value)
    ids = _seed_completed_sale(api, admin, desk)

    denied = api.post(
        "/v1/payments/reconcile",
        headers=desk,
        json={"payment_ids": [ids["payment_id"]], "status": "RECONCILED"},
    )
    assert denied.status_code == 403

    ok = api.post(
        "/v1/payments/reconcile",
        headers=accountant,
        json={"payment_ids": [ids["payment_id"]], "status": "RECONCILED"},
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["updated"] == 1

    sale = api.get(f"/v1/sales/{ids['sale_id']}", headers=desk)
    assert sale.status_code == 200
    payment = sale.json()["payments"][0]
    assert payment["amount"] == "200.00"
    assert payment["reconciliation_status"] == "RECONCILED"
