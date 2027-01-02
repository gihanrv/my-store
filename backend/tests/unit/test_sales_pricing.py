"""Unit tests for sale/bracelet pricing math."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.modules.sales.pricing import apply_discount, line_total_grams, line_total_units, money, sale_total


def test_line_totals_use_decimal_money() -> None:
    assert line_total_units(unit_price=Decimal("25.00"), quantity_units=5) == Decimal("125.00")
    assert line_total_grams(
        price_per_gram=Decimal("12.50"), quantity_grams=Decimal("4.400")
    ) == Decimal("55.00")


def test_discount_amount_and_percent() -> None:
    subtotal = Decimal("1000.00")
    assert apply_discount(subtotal=subtotal, discount_type="amount", discount_value=Decimal("100")) == Decimal(
        "100.00"
    )
    assert apply_discount(subtotal=subtotal, discount_type="percent", discount_value=Decimal("10")) == Decimal(
        "100.00"
    )


def test_discount_cannot_exceed_subtotal() -> None:
    with pytest.raises(ValueError):
        apply_discount(subtotal=Decimal("50.00"), discount_type="amount", discount_value=Decimal("60"))


def test_sale_total_tax_inclusive_no_extra_tax() -> None:
    assert sale_total(subtotal=Decimal("500.00"), discount_total=Decimal("50.00")) == Decimal("450.00")
    assert money("1.005") == Decimal("1.01")
