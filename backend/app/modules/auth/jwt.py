"""JWT verification for Cognito and local test tokens."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import httpx
import jwt
from jwt import PyJWKClient

from app.core.config import Settings, get_settings
from app.core.errors import AppError


@dataclass(frozen=True, slots=True)
class VerifiedToken:
    subject: str
    claims: dict[str, Any]
    token_use: str | None


class TokenVerifier:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._jwks_client: PyJWKClient | None = None
        self._jwks_loaded_at: float = 0.0

    def _get_jwks_client(self) -> PyJWKClient:
        # Refresh JWKS client occasionally so key rotation is picked up.
        now = time.monotonic()
        if self._jwks_client is None or (now - self._jwks_loaded_at) > 3600:
            self._jwks_client = PyJWKClient(self.settings.cognito_jwks_url, cache_keys=True)
            self._jwks_loaded_at = now
        return self._jwks_client

    def verify(self, token: str) -> VerifiedToken:
        if self.settings.auth_mode == "test":
            return self._verify_test_token(token)
        return self._verify_cognito_token(token)

    def _verify_test_token(self, token: str) -> VerifiedToken:
        try:
            claims = jwt.decode(
                token,
                key=self.settings.auth_test_secret,
                algorithms=["HS256"],
                audience=self.settings.auth_test_audience,
                issuer=self.settings.auth_test_issuer,
                options={"require": ["exp", "iat", "sub", "iss", "aud"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise AppError(
                status_code=401, title="Unauthorized", detail="Token has expired"
            ) from exc
        except jwt.InvalidTokenError as exc:
            raise AppError(
                status_code=401, title="Unauthorized", detail="Invalid authentication token"
            ) from exc

        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject:
            raise AppError(status_code=401, title="Unauthorized", detail="Token subject missing")
        token_use = claims.get("token_use")
        return VerifiedToken(
            subject=subject,
            claims=claims,
            token_use=token_use if isinstance(token_use, str) else None,
        )

    def _verify_cognito_token(self, token: str) -> VerifiedToken:
        if not self.settings.cognito_user_pool_id or not self.settings.cognito_app_client_id:
            raise AppError(
                status_code=500,
                title="Configuration Error",
                detail="Cognito is not configured",
            )

        try:
            signing_key = self._get_jwks_client().get_signing_key_from_jwt(token)
            decode_kwargs: dict[str, Any] = {
                "algorithms": ["RS256"],
                "issuer": self.settings.cognito_issuer,
                "options": {"require": ["exp", "iat", "sub", "iss"]},
            }
            # Cognito access tokens use client_id; ID tokens use aud.
            if self.settings.cognito_expected_token_use == "id":
                decode_kwargs["audience"] = self.settings.cognito_app_client_id
            claims = jwt.decode(token, signing_key.key, **decode_kwargs)
        except jwt.ExpiredSignatureError as exc:
            raise AppError(
                status_code=401, title="Unauthorized", detail="Token has expired"
            ) from exc
        except (jwt.InvalidTokenError, httpx.HTTPError) as exc:
            raise AppError(
                status_code=401, title="Unauthorized", detail="Invalid authentication token"
            ) from exc

        token_use = claims.get("token_use")
        expected_use = self.settings.cognito_expected_token_use
        if token_use != expected_use:
            raise AppError(
                status_code=401,
                title="Unauthorized",
                detail="Unexpected token use",
            )

        if expected_use == "access":
            client_id = claims.get("client_id")
            if client_id != self.settings.cognito_app_client_id:
                raise AppError(
                    status_code=401,
                    title="Unauthorized",
                    detail="Token audience/client mismatch",
                )
        else:
            aud = claims.get("aud")
            if aud != self.settings.cognito_app_client_id:
                raise AppError(
                    status_code=401,
                    title="Unauthorized",
                    detail="Token audience/client mismatch",
                )

        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject:
            raise AppError(status_code=401, title="Unauthorized", detail="Token subject missing")

        return VerifiedToken(subject=subject, claims=claims, token_use=str(token_use))


_verifier: TokenVerifier | None = None


def get_token_verifier() -> TokenVerifier:
    global _verifier
    if _verifier is None:
        _verifier = TokenVerifier()
    return _verifier


def reset_token_verifier() -> None:
    global _verifier
    _verifier = None
