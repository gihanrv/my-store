"""Product schema and low-stock helper tests."""

from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.models.catalog import Product
from app.modules.products.schemas import ProductCreate
from app.modules.products.service import ProductService


def test_unit_based_requires_unit_fields() -> None:
    with pytest.raises(ValidationError):
        ProductCreate(
            sku="A1",
            name="Bead",
            category_id=uuid4(),
            unit_type="UNIT_BASED",
            purchase_cost=Decimal("10.00"),
        )


def test_weight_based_rejects_unit_stock() -> None:
    with pytest.raises(ValidationError):
        ProductCreate(
            sku="W1",
            name="Quartz",
            category_id=uuid4(),
            unit_type="WEIGHT_BASED",
            purchase_cost=Decimal("10.00"),
            price_per_gram=Decimal("2.00"),
            stock_on_hand_grams=Decimal("100.000"),
            stock_on_hand_units=5,
        )


def test_service_requires_price_and_duration() -> None:
    with pytest.raises(ValidationError):
        ProductCreate(
            sku="S1",
            name="Reiki",
            category_id=uuid4(),
            unit_type="SERVICE",
            purchase_cost=Decimal("0.00"),
            selling_price=Decimal("3500.00"),
        )


def test_service_rejects_stock_fields() -> None:
    with pytest.raises(ValidationError):
        ProductCreate(
            sku="S2",
            name="Tarot",
            category_id=uuid4(),
            unit_type="SERVICE",
            purchase_cost=Decimal("0.00"),
            selling_price=Decimal("2500.00"),
            duration_minutes=30,
            stock_on_hand_units=1,
        )


def test_low_stock_detection_units() -> None:
    product = Product(
        sku="X",
        name="X",
        category_id=uuid4(),
        unit_type="UNIT_BASED",
        purchase_cost=Decimal("1.00"),
        selling_price=Decimal("2.00"),
        stock_on_hand_units=3,
        min_stock_units=5,
        status="ACTIVE",
        version=1,
    )
    assert ProductService.is_low_stock(product) is True
