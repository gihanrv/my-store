"""Integration tests for customer and inventory modules."""

from __future__ import annotations

from collections.abc import Iterator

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


def _auth(api: TestClient, engine: Engine, role: str) -> tuple[dict[str, str], str]:
    session = make_session(engine)
    _, sub = provision_user(session, role_code=role)
    session.close()
    token = mint_token(sub=sub)
    return {"Authorization": f"Bearer {token}"}, sub


def test_create_and_search_customer(api: TestClient, migrated_engine: Engine) -> None:
    headers, _ = _auth(api, migrated_engine, RoleCode.FRONT_DESK.value)
    created = api.post(
        "/v1/customers",
        headers=headers,
        json={"full_name": "Nimal Perera", "email": "Nimal.Perera@Example.com", "phone": "0771234567"},
    )
    assert created.status_code == 200
    body = created.json()
    assert body["email"] == "nimal.perera@example.com"
    assert body["customer_number"].startswith("CSHA-C-")

    dup = api.post(
        "/v1/customers",
        headers=headers,
        json={"full_name": "Other", "email": "nimal.perera@example.com"},
    )
    assert dup.status_code == 409

    listed = api.get("/v1/customers", headers=headers, params={"q": "Nimal"})
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1


def test_customer_csv_import_preview_and_commit(api: TestClient, migrated_engine: Engine) -> None:
    headers, _ = _auth(api, migrated_engine, RoleCode.ADMIN.value)
    csv_text = (
        "full_name,email,phone\n"
        "Ayesha Silva,ayesha.import@example.com,0711111111\n"
        "Dup User,ayesha.import@example.com,0712222222\n"
        ",missing.name@example.com,0713333333\n"
    )
    job = api.post(
        "/v1/customers/imports",
        headers=headers,
        json={"source_filename": "customers.csv", "csv_text": csv_text},
    )
    assert job.status_code == 200
    job_id = job.json()["id"]

    preview = api.post(f"/v1/customers/imports/{job_id}/preview", headers=headers)
    assert preview.status_code == 200
    stats = preview.json()["preview_stats"]
    assert stats["create"] == 1
    assert stats["skip_duplicate"] == 1
    assert stats["error"] == 1

    # Seed existing email before commit by creating first row manually then re-preview path:
    commit = api.post(f"/v1/customers/imports/{job_id}/commit", headers=headers)
    assert commit.status_code == 200
    assert commit.json()["status"] == "COMMITTED"
    assert commit.json()["preview_stats"]["committed_creates"] == 1


def test_cross_customer_access_denied(api: TestClient, migrated_engine: Engine) -> None:
    staff_headers, _ = _auth(api, migrated_engine, RoleCode.FRONT_DESK.value)
    created = api.post(
        "/v1/customers",
        headers=staff_headers,
        json={"full_name": "Private Customer", "email": "private.customer@example.com"},
    )
    assert created.status_code == 200, created.text
    customer_id = created.json()["id"]

    session = make_session(migrated_engine)
    _, sub = provision_user(
        session, role_code=RoleCode.CUSTOMER.value, email="self.customer@example.com", with_customer=True
    )
    session.close()
    customer_headers = {"Authorization": f"Bearer {mint_token(sub=sub)}"}

    denied = api.get(f"/v1/customers/{customer_id}", headers=customer_headers)
    assert denied.status_code == 403


def test_product_create_adjust_and_low_stock(api: TestClient, migrated_engine: Engine) -> None:
    headers, _ = _auth(api, migrated_engine, RoleCode.ADMIN.value)
    category = api.post("/v1/categories", headers=headers, json={"name": "Bracelets"})
    assert category.status_code == 200
    category_id = category.json()["id"]

    product = api.post(
        "/v1/products",
        headers=headers,
        json={
            "sku": "RQ-BEAD-01",
            "name": "Rose Quartz Bead",
            "category_id": category_id,
            "unit_type": "UNIT_BASED",
            "purchase_cost": "10.00",
            "selling_price": "25.00",
            "stock_on_hand_units": 5,
            "min_stock_units": 10,
        },
    )
    assert product.status_code == 200
    product_id = product.json()["id"]
    assert product.json()["purchase_cost"] == "10.00"

    # Front desk can read products but not costs
    fd_headers, _ = _auth(api, migrated_engine, RoleCode.FRONT_DESK.value)
    visible = api.get(f"/v1/products/{product_id}", headers=fd_headers)
    assert visible.status_code == 200
    assert visible.json()["purchase_cost"] is None

    low = api.get("/v1/inventory/low-stock", headers=headers)
    assert low.status_code == 200
    assert any(item["product_id"] == product_id for item in low.json())

    ok_adjust = api.post(
        "/v1/inventory/adjustments",
        headers=headers,
        json={"product_id": product_id, "quantity_units": 20, "reason": "New shipment"},
    )
    assert ok_adjust.status_code == 200

    oversell = api.post(
        "/v1/inventory/adjustments",
        headers=headers,
        json={"product_id": product_id, "quantity_units": -999, "reason": "Bad deduct"},
    )
    assert oversell.status_code == 409

    movements = api.get("/v1/inventory/movements", headers=headers, params={"product_id": product_id})
    assert movements.status_code == 200
    assert movements.json()["total"] >= 1


def test_weight_product_and_archive(api: TestClient, migrated_engine: Engine) -> None:
    headers, _ = _auth(api, migrated_engine, RoleCode.ADMIN.value)
    category = api.post("/v1/categories", headers=headers, json={"name": "Raw Crystals"})
    category_id = category.json()["id"]
    product = api.post(
        "/v1/products",
        headers=headers,
        json={
            "sku": "AMETHYST-G",
            "name": "Amethyst",
            "category_id": category_id,
            "unit_type": "WEIGHT_BASED",
            "purchase_cost": "5.00",
            "price_per_gram": "12.50",
            "stock_on_hand_grams": "100.000",
            "min_stock_grams": "20.000",
        },
    )
    assert product.status_code == 200
    product_id = product.json()["id"]

    adjust = api.post(
        "/v1/inventory/adjustments",
        headers=headers,
        json={
            "product_id": product_id,
            "quantity_grams": "-15.500",
            "reason": "Sample use",
        },
    )
    assert adjust.status_code == 200

    archived = api.post(f"/v1/products/{product_id}/archive", headers=headers)
    assert archived.status_code == 200
    assert archived.json()["status"] == "ARCHIVED"

    blocked = api.post(
        "/v1/inventory/adjustments",
        headers=headers,
        json={"product_id": product_id, "quantity_grams": "1.000", "reason": "Nope"},
    )
    assert blocked.status_code == 409


def test_front_desk_cannot_export_or_import(api: TestClient, migrated_engine: Engine) -> None:
    headers, _ = _auth(api, migrated_engine, RoleCode.FRONT_DESK.value)
    exported = api.get("/v1/customers/export", headers=headers)
    assert exported.status_code == 403
    imported = api.post(
        "/v1/customers/imports",
        headers=headers,
        json={"source_filename": "x.csv", "csv_text": "full_name\nA\n"},
    )
    assert imported.status_code == 403
