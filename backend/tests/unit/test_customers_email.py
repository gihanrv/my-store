"""Customer email normalization tests."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.modules.customers.email_norm import normalize_email
from app.modules.customers.schemas import CustomerCreate


def test_normalize_email_lower_and_strip() -> None:
    assert normalize_email("  Front.Desk@Example.COM ") == "front.desk@example.com"
    assert normalize_email(None) is None
    assert normalize_email("   ") is None


def test_customer_create_rejects_invalid_email() -> None:
    with pytest.raises(ValidationError):
        CustomerCreate(full_name="A", email="not-an-email")
