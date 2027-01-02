"""Integration tests for bracelet sales finalization."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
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


def _headers(api: TestClient, engine: Engine, role: str) -> dict[str, str]:
    session = make_session(engine)
    _, sub = provision_user(session, role_code=role)
    session.close()
    return {"Authorization": f"Bearer {mint_token(sub=sub)}"}


def _seed_catalog(api: TestClient, headers: dict[str, str]) -> dict[str, str]:
    category = api.post("/v1/categories", headers=headers, json={"name": f"Beads-{uuid4().hex[:6]}"})
    assert category.status_code == 200
    category_id = category.json()["id"]

    def product(**payload: object) -> str:
        response = api.post("/v1/products", headers=headers, json=payload)
        assert response.status_code == 200, response.text
        return response.json()["id"]

    rose = product(
        sku=f"RQ-{uuid4().hex[:6]}",
        name="Rose Quartz Bead",
        category_id=category_id,
        unit_type="UNIT_BASED",
        purchase_cost="10.00",
        selling_price="50.00",
        stock_on_hand_units=20,
        min_stock_units=2,
    )
    amethyst = product(
        sku=f"AM-{uuid4().hex[:6]}",
        name="Amethyst Bead",
        category_id=category_id,
        unit_type="UNIT_BASED",
        purchase_cost="12.00",
        selling_price="60.00",
        stock_on_hand_units=20,
        min_stock_units=2,
    )
    assembly = product(
        sku=f"ASM-{uuid4().hex[:6]}",
        name="Assembly Charge",
        category_id=category_id,
        unit_type="UNIT_BASED",
        purchase_cost="0.00",
        selling_price="400.00",
        stock_on_hand_units=100,
        min_stock_units=0,
    )
    customer = api.post(
        "/v1/customers",
        headers=headers,
        json={"full_name": "Bracelet Buyer", "email": f"buyer-{uuid4().hex[:6]}@example.com"},
    )
    assert customer.status_code == 200, customer.text
    return {
        "customer_id": customer.json()["id"],
        "rose": rose,
        "amethyst": amethyst,
        "assembly": assembly,
    }


def test_quote_and_finalize_bracelet_idempotent(api: TestClient, migrated_engine: Engine) -> None:
    admin = _headers(api, migrated_engine, RoleCode.ADMIN.value)
    desk = _headers(api, migrated_engine, RoleCode.FRONT_DESK.value)
    ids = _seed_catalog(api, admin)

    quote_body = {
        "customer_id": ids["customer_id"],
        "components": [
            {"product_id": ids["rose"], "quantity_units": 5},
            {"product_id": ids["amethyst"], "quantity_units": 4},
        ],
        "assembly_product_id": ids["assembly"],
    }
    quote = api.post("/v1/bracelets/quotes", headers=desk, json=quote_body)
    assert quote.status_code == 200, quote.text
    # 5*50 + 4*60 + 400 = 250 + 240 + 400 = 890
    assert quote.json()["total"] == "890.00"

    finalize_body = {
        **quote_body,
        "payments": [
            {"method": "CASH", "amount": "500.00"},
            {"method": "CARD_TERMINAL", "amount": "390.00", "external_reference": "TERM-1"},
        ],
    }
    key = str(uuid4())
    first = api.post(
        "/v1/sales/bracelets/finalize",
        headers={**desk, "Idempotency-Key": key},
        json=finalize_body,
    )
    assert first.status_code == 200, first.text
    sale = first.json()
    assert sale["status"] == "COMPLETED"
    assert sale["total"] == "890.00"
    assert sale["invoice_number"].startswith("CSHA-")
    assert len(sale["payments"]) == 2

    second = api.post(
        "/v1/sales/bracelets/finalize",
        headers={**desk, "Idempotency-Key": key},
        json=finalize_body,
    )
    assert second.status_code == 200
    assert second.json()["id"] == sale["id"]

    product = api.get(f"/v1/products/{ids['rose']}", headers=desk)
    assert product.json()["stock_on_hand_units"] == 15


def test_finalize_rejects_insufficient_stock(api: TestClient, migrated_engine: Engine) -> None:
    admin = _headers(api, migrated_engine, RoleCode.ADMIN.value)
    desk = _headers(api, migrated_engine, RoleCode.FRONT_DESK.value)
    ids = _seed_catalog(api, admin)
    body = {
        "customer_id": ids["customer_id"],
        "components": [{"product_id": ids["rose"], "quantity_units": 999}],
        "payments": [{"method": "CASH", "amount": "1.00"}],
    }
    response = api.post(
        "/v1/sales/bracelets/finalize",
        headers={**desk, "Idempotency-Key": str(uuid4())},
        json=body,
    )
    assert response.status_code == 409


def test_finalize_requires_matching_payments(api: TestClient, migrated_engine: Engine) -> None:
    admin = _headers(api, migrated_engine, RoleCode.ADMIN.value)
    desk = _headers(api, migrated_engine, RoleCode.FRONT_DESK.value)
    ids = _seed_catalog(api, admin)
    body = {
        "customer_id": ids["customer_id"],
        "components": [{"product_id": ids["rose"], "quantity_units": 2}],
        "assembly_product_id": ids["assembly"],
        "payments": [{"method": "CASH", "amount": "10.00"}],
    }
    response = api.post(
        "/v1/sales/bracelets/finalize",
        headers={**desk, "Idempotency-Key": str(uuid4())},
        json=body,
    )
    assert response.status_code == 422


def test_discount_requires_auth_code_and_refund_flow(api: TestClient, migrated_engine: Engine) -> None:
    admin = _headers(api, migrated_engine, RoleCode.ADMIN.value)
    desk = _headers(api, migrated_engine, RoleCode.FRONT_DESK.value)
    ids = _seed_catalog(api, admin)

    code_resp = api.post(
        "/v1/authorization-codes",
        headers=admin,
        json={
            "purpose": "DISCOUNT",
            "expires_at": (datetime.now(UTC) + timedelta(hours=2)).isoformat(),
            "max_amount": "200.00",
        },
    )
    assert code_resp.status_code == 200
    discount_code = code_resp.json()["code"]

    # 5*50 + 400 = 650, discount 100 => 550
    body = {
        "customer_id": ids["customer_id"],
        "components": [{"product_id": ids["rose"], "quantity_units": 5}],
        "assembly_product_id": ids["assembly"],
        "discount": {"type": "amount", "value": "100.00", "authorization_code": discount_code},
        "payments": [{"method": "CASH", "amount": "550.00"}],
    }
    sale_resp = api.post(
        "/v1/sales/bracelets/finalize",
        headers={**desk, "Idempotency-Key": str(uuid4())},
        json=body,
    )
    assert sale_resp.status_code == 200, sale_resp.text
    assert sale_resp.json()["discount_total"] == "100.00"
    sale_id = sale_resp.json()["id"]

    refund_code = api.post(
        "/v1/authorization-codes",
        headers=admin,
        json={
            "purpose": "REFUND",
            "expires_at": (datetime.now(UTC) + timedelta(hours=2)).isoformat(),
            "max_amount": "100.00",
        },
    )
    assert refund_code.status_code == 200
    refund = api.post(
        f"/v1/sales/{sale_id}/refunds",
        headers=desk,
        json={
            "amount": "50.00",
            "reason": "Customer partial return",
            "authorization_code": refund_code.json()["code"],
        },
    )
    assert refund.status_code == 200, refund.text
    assert refund.json()["amount"] == "50.00"


def test_quote_and_finalize_mixed_products_and_services(api: TestClient, migrated_engine: Engine) -> None:
    admin = _headers(api, migrated_engine, RoleCode.ADMIN.value)
    desk = _headers(api, migrated_engine, RoleCode.FRONT_DESK.value)
    ids = _seed_catalog(api, admin)

    category = api.post("/v1/categories", headers=admin, json={"name": f"Services-{uuid4().hex[:6]}"})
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
    assert service.json()["duration_minutes"] == 30
    service_id = service.json()["id"]

    listed = api.get("/v1/services", headers=desk)
    assert listed.status_code == 200
    assert any(row["id"] == service_id for row in listed.json()["data"])

    quote_body = {
        "customer_id": ids["customer_id"],
        "lines": [
            {"product_id": ids["rose"], "quantity_units": 2},
            {"product_id": service_id, "quantity_units": 1},
        ],
    }
    quote = api.post("/v1/sales/quotes", headers=desk, json=quote_body)
    assert quote.status_code == 200, quote.text
    # 2*50 + 3500 = 3600
    assert quote.json()["total"] == "3600.00"
    assert len(quote.json()["lines"]) == 2

    finalize_body = {
        **quote_body,
        "payments": [{"method": "CASH", "amount": "3600.00"}],
    }
    key = str(uuid4())
    first = api.post(
        "/v1/sales/finalize",
        headers={**desk, "Idempotency-Key": key},
        json=finalize_body,
    )
    assert first.status_code == 200, first.text
    sale = first.json()
    assert sale["status"] == "COMPLETED"
    assert sale["sale_type"] == "STANDARD"
    assert sale["total"] == "3600.00"
    assert sale["invoice_number"].startswith("CSHA-")
    assert len(sale["items"]) == 2

    second = api.post(
        "/v1/sales/finalize",
        headers={**desk, "Idempotency-Key": key},
        json=finalize_body,
    )
    assert second.status_code == 200
    assert second.json()["id"] == sale["id"]

    product = api.get(f"/v1/products/{ids['rose']}", headers=desk)
    assert product.json()["stock_on_hand_units"] == 18

    adjust = api.post(
        "/v1/inventory/adjustments",
        headers=admin,
        json={"product_id": service_id, "quantity_units": 1, "reason": "should fail"},
    )
    assert adjust.status_code == 422


def test_customer_cannot_read_other_sale(api: TestClient, migrated_engine: Engine) -> None:
    admin = _headers(api, migrated_engine, RoleCode.ADMIN.value)
    desk = _headers(api, migrated_engine, RoleCode.FRONT_DESK.value)
    ids = _seed_catalog(api, admin)
    body = {
        "customer_id": ids["customer_id"],
        "components": [{"product_id": ids["rose"], "quantity_units": 1}],
        "payments": [{"method": "CASH", "amount": "50.00"}],
    }
    sale = api.post(
        "/v1/sales/bracelets/finalize",
        headers={**desk, "Idempotency-Key": str(uuid4())},
        json=body,
    )
    assert sale.status_code == 200
    sale_id = sale.json()["id"]

    session = make_session(migrated_engine)
    _, sub = provision_user(
        session, role_code=RoleCode.CUSTOMER.value, email=f"other-{uuid4().hex[:6]}@example.com", with_customer=True
    )
    session.close()
    customer_headers = {"Authorization": f"Bearer {mint_token(sub=sub)}"}
    denied = api.get(f"/v1/sales/{sale_id}", headers=customer_headers)
    assert denied.status_code == 403
