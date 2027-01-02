"""Pure pricing helpers for bracelet quotes and sale totals."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

TWOPLACES = Decimal("0.01")
THREEPLACES = Decimal("0.001")


def money(value: Decimal | int | str) -> Decimal:
    return Decimal(value).quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def weight(value: Decimal | int | str) -> Decimal:
    return Decimal(value).quantize(THREEPLACES, rounding=ROUND_HALF_UP)


@dataclass(frozen=True, slots=True)
class PricedLine:
    product_id: uuid.UUID
    sku: str
    name: str
    quantity_units: int | None
    quantity_grams: Decimal | None
    unit_price: Decimal
    line_total: Decimal
    is_assembly_charge: bool = False


def line_total_units(*, unit_price: Decimal, quantity_units: int) -> Decimal:
    if quantity_units <= 0:
        raise ValueError("quantity_units must be positive")
    return money(unit_price * Decimal(quantity_units))


def line_total_grams(*, price_per_gram: Decimal, quantity_grams: Decimal) -> Decimal:
    qty = weight(quantity_grams)
    if qty <= 0:
        raise ValueError("quantity_grams must be positive")
    return money(price_per_gram * qty)


def apply_discount(
    *,
    subtotal: Decimal,
    discount_type: str | None,
    discount_value: Decimal | None,
) -> Decimal:
    subtotal = money(subtotal)
    if not discount_type or discount_value is None:
        return money("0.00")
    if discount_type == "amount":
        discount = money(discount_value)
    elif discount_type == "percent":
        if discount_value < 0 or discount_value > 100:
            raise ValueError("discount percent must be between 0 and 100")
        discount = money(subtotal * (Decimal(discount_value) / Decimal("100")))
    else:
        raise ValueError("discount_type must be amount or percent")
    if discount > subtotal:
        raise ValueError("discount cannot exceed subtotal")
    return discount


def sale_total(*, subtotal: Decimal, discount_total: Decimal) -> Decimal:
    # Tax-inclusive prices; tax_total remains 0.00 in MVP.
    return money(money(subtotal) - money(discount_total))
