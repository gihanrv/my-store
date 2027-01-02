"""Unit tests for authorization code hashing helpers."""

from __future__ import annotations

from app.modules.auth.codes import generate_plaintext_code, hash_authorization_code


def test_hash_is_deterministic_and_not_plaintext() -> None:
    code = "abc123"
    digest = hash_authorization_code(code)
    assert digest == hash_authorization_code(code)
    assert digest != code
    assert len(digest) == 64


def test_generated_codes_are_unique() -> None:
    values = {generate_plaintext_code() for _ in range(20)}
    assert len(values) == 20
