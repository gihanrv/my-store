"""Unit tests for JWT verification."""

from __future__ import annotations

import time

import jwt
import pytest

from app.core.config import Settings
from app.core.errors import AppError
from app.modules.auth.jwt import TokenVerifier


def _settings() -> Settings:
    return Settings(
        auth_mode="test",
        environment="local",
        auth_test_secret="unit-test-secret-must-be-32b-min!!",
        auth_test_issuer="https://unit-test-issuer/",
        auth_test_audience="unit-test-client",
    )


def _token(**overrides: object) -> str:
    now = int(time.time())
    payload = {
        "sub": "cognito-sub-1",
        "iss": "https://unit-test-issuer/",
        "aud": "unit-test-client",
        "iat": now,
        "exp": now + 300,
        "token_use": "access",
    }
    payload.update(overrides)
    return jwt.encode(payload, "unit-test-secret-must-be-32b-min!!", algorithm="HS256")


def test_valid_test_token() -> None:
    verified = TokenVerifier(_settings()).verify(_token())
    assert verified.subject == "cognito-sub-1"


def test_expired_token_rejected() -> None:
    token = _token(exp=int(time.time()) - 10)
    with pytest.raises(AppError) as exc:
        TokenVerifier(_settings()).verify(token)
    assert exc.value.status_code == 401
    assert "expired" in exc.value.detail.lower()


def test_wrong_audience_rejected() -> None:
    token = _token(aud="someone-else")
    with pytest.raises(AppError) as exc:
        TokenVerifier(_settings()).verify(token)
    assert exc.value.status_code == 401


def test_invalid_signature_rejected() -> None:
    token = jwt.encode(
        {
            "sub": "x",
            "iss": "https://unit-test-issuer/",
            "aud": "unit-test-client",
            "iat": int(time.time()),
            "exp": int(time.time()) + 60,
        },
        "wrong-secret-must-be-32-bytes-min!",
        algorithm="HS256",
    )
    with pytest.raises(AppError) as exc:
        TokenVerifier(_settings()).verify(token)
    assert exc.value.status_code == 401


def test_missing_sub_rejected() -> None:
    token = _token(sub="")
    with pytest.raises(AppError) as exc:
        TokenVerifier(_settings()).verify(token)
    assert exc.value.status_code == 401
