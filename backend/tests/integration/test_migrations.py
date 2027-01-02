"""Integration tests for Alembic migrations and core schema rules."""

from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from app.core.enums import RoleCode, TaxMode
from app.db_seeds import BUSINESS_SETTINGS, PERMISSIONS, ROLE_DEFINITIONS
from app.models.base import new_uuid

pytestmark = pytest.mark.integration


def test_migration_creates_expected_tables(migrated_engine: Engine) -> None:
    with migrated_engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' ORDER BY table_name"
            )
        ).scalars().all()
    expected = {
        "alembic_version",
        "audit_logs",
        "authorization_codes",
        "bracelet_components",
        "business_settings",
        "categories",
        "customers",
        "expenses",
        "import_job_rows",
        "import_jobs",
        "inventory_movements",
        "invoice_number_sequences",
        "invoices",
        "notification_events",
        "payments",
        "permissions",
        "products",
        "refunds",
        "role_permissions",
        "roles",
        "sale_items",
        "sales",
        "suppliers",
        "user_roles",
        "users",
    }
    assert expected.issubset(set(rows))


def test_seed_roles_permissions_and_settings(migrated_engine: Engine) -> None:
    with migrated_engine.connect() as conn:
        role_count = conn.execute(text("SELECT COUNT(*) FROM roles")).scalar_one()
        perm_count = conn.execute(text("SELECT COUNT(*) FROM permissions")).scalar_one()
        settings = dict(
            conn.execute(text("SELECT key, value FROM business_settings")).all()
        )
        tax_mode = conn.execute(
            text("SELECT value FROM business_settings WHERE key = 'tax_mode'")
        ).scalar_one()
        owner_perms = conn.execute(
            text(
                "SELECT COUNT(*) FROM role_permissions rp "
                "JOIN roles r ON r.id = rp.role_id WHERE r.code = :code"
            ),
            {"code": RoleCode.SYSTEM_OWNER.value},
        ).scalar_one()

    assert role_count == len(ROLE_DEFINITIONS)
    assert perm_count == len(PERMISSIONS)
    assert tax_mode == TaxMode.INCLUSIVE_NO_BREAKDOWN.value
    assert settings["business_legal_name"] == "Cerridwen Spiritual Healing Academy"
    assert settings["business_address"] == "112 Bernard Soysa Mawatha, Colombo 00500"
    assert owner_perms == len(PERMISSIONS)
    assert len(BUSINESS_SETTINGS) == len(settings)


def test_product_unit_type_check_rejects_negative_stock(migrated_engine: Engine) -> None:
    category_id = new_uuid()
    product_id = new_uuid()
    with migrated_engine.connect() as conn:
        conn.execute(
            text("INSERT INTO categories (id, name, status) VALUES (:id, :name, 'ACTIVE')"),
            {"id": category_id, "name": f"Crystals-{category_id.hex[:8]}"},
        )
        conn.commit()
        with pytest.raises(IntegrityError), conn.begin():
            conn.execute(
                text(
                    "INSERT INTO products ("
                    "id, sku, name, category_id, unit_type, purchase_cost, "
                    "selling_price, stock_on_hand_units, status, version"
                    ") VALUES ("
                    ":id, :sku, 'Rose Quartz Bead', :category_id, 'UNIT_BASED', "
                    "10.00, 25.00, -1, 'ACTIVE', 1)"
                ),
                {
                    "id": product_id,
                    "sku": f"SKU-{product_id.hex[:8]}",
                    "category_id": category_id,
                },
            )


def test_product_unit_based_insert_and_citext_email(migrated_engine: Engine) -> None:
    category_id = new_uuid()
    product_id = new_uuid()
    user_id = new_uuid()
    with migrated_engine.begin() as conn:
        conn.execute(
            text("INSERT INTO categories (id, name, status) VALUES (:id, :name, 'ACTIVE')"),
            {"id": category_id, "name": f"Beads-{category_id.hex[:8]}"},
        )
        conn.execute(
            text(
                "INSERT INTO products ("
                "id, sku, name, category_id, unit_type, purchase_cost, "
                "selling_price, stock_on_hand_units, status, version"
                ") VALUES ("
                ":id, :sku, 'Amethyst Bead', :category_id, 'UNIT_BASED', "
                ":cost, :price, 100, 'ACTIVE', 1)"
            ),
            {
                "id": product_id,
                "sku": f"SKU-{product_id.hex[:8]}",
                "category_id": category_id,
                "cost": Decimal("15.50"),
                "price": Decimal("40.00"),
            },
        )
        conn.execute(
            text(
                "INSERT INTO users (id, cognito_sub, email, full_name, status, is_staff) "
                "VALUES (:id, :sub, :email, 'Test User', 'ACTIVE', true)"
            ),
            {
                "id": user_id,
                "sub": f"sub-{user_id.hex}",
                "email": "Front.Desk@CerridwenHealing.com",
            },
        )

    with migrated_engine.connect() as conn, pytest.raises(IntegrityError), conn.begin():
        conn.execute(
            text(
                "INSERT INTO users (id, cognito_sub, email, full_name, status, is_staff) "
                "VALUES (:id, :sub, :email, 'Dup', 'ACTIVE', false)"
            ),
            {
                "id": new_uuid(),
                "sub": "other-sub",
                "email": "front.desk@cerridwenhealing.com",
            },
        )


def test_sale_currency_must_be_lkr(migrated_engine: Engine) -> None:
    customer_id = new_uuid()
    with migrated_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO customers (id, customer_number, full_name, status, marketing_opt_in) "
                "VALUES (:id, :num, 'Walk In', 'ACTIVE', false)"
            ),
            {"id": customer_id, "num": f"C-{customer_id.hex[:8]}"},
        )

    with migrated_engine.connect() as conn, pytest.raises(IntegrityError), conn.begin():
        conn.execute(
            text(
                "INSERT INTO sales ("
                "id, customer_id, status, sale_type, subtotal, discount_total, "
                "tax_total, total, currency_code"
                ") VALUES ("
                ":id, :customer_id, 'DRAFT', 'STANDARD', 0, 0, 0, 0, 'USD')"
            ),
            {"id": new_uuid(), "customer_id": customer_id},
        )
