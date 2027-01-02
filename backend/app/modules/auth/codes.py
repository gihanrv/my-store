"""Admin authorization code generation and hashing."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import AuthorizationCodePurpose
from app.core.errors import AppError
from app.models.authorization_code import AuthorizationCode
from app.modules.auth.principal import Principal


def hash_authorization_code(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def generate_plaintext_code() -> str:
    # Human-transmissible code for front desk (not a password).
    return secrets.token_urlsafe(12)


class AuthorizationCodeService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create(
        self,
        *,
        principal: Principal,
        purpose: str,
        expires_at: datetime,
        max_amount: Decimal | None,
        max_percent: Decimal | None,
    ) -> tuple[AuthorizationCode, str]:
        principal.require_permission("auth_codes:generate")
        if purpose not in {AuthorizationCodePurpose.DISCOUNT.value, AuthorizationCodePurpose.REFUND.value}:
            raise AppError(status_code=422, title="Validation Error", detail="Invalid purpose")
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if expires_at <= datetime.now(UTC):
            raise AppError(
                status_code=422,
                title="Validation Error",
                detail="expires_at must be in the future",
            )

        plaintext = generate_plaintext_code()
        row = AuthorizationCode(
            code_hash=hash_authorization_code(plaintext),
            purpose=purpose,
            max_amount=max_amount,
            max_percent=max_percent,
            expires_at=expires_at,
            created_by=principal.user_id,
        )
        self.session.add(row)
        self.session.flush()
        return row, plaintext

    def list_metadata(self, *, principal: Principal, limit: int = 50) -> list[AuthorizationCode]:
        principal.require_permission("auth_codes:read")
        limit = max(1, min(limit, 100))
        stmt = (
            select(AuthorizationCode)
            .order_by(AuthorizationCode.created_at.desc())
            .limit(limit)
        )
        return list(self.session.scalars(stmt).all())

    def redeem(
        self,
        *,
        principal: Principal,
        plaintext_code: str,
        purpose: str,
        amount: Decimal | None = None,
        percent: Decimal | None = None,
        for_type: str,
        for_id: uuid.UUID,
    ) -> AuthorizationCode:
        """Validate and consume a single-use code. Call inside the business transaction."""
        code_hash = hash_authorization_code(plaintext_code)
        stmt = (
            select(AuthorizationCode)
            .where(AuthorizationCode.code_hash == code_hash)
            .with_for_update()
        )
        row = self.session.scalars(stmt).first()
        if row is None:
            raise AppError(status_code=403, title="Forbidden", detail="Invalid authorization code")
        if row.purpose != purpose:
            raise AppError(status_code=403, title="Forbidden", detail="Authorization code purpose mismatch")
        if row.redeemed_at is not None:
            raise AppError(status_code=403, title="Forbidden", detail="Authorization code already used")
        if row.expires_at <= datetime.now(UTC):
            raise AppError(status_code=403, title="Forbidden", detail="Authorization code expired")
        if row.max_amount is not None and amount is not None and amount > row.max_amount:
            raise AppError(status_code=403, title="Forbidden", detail="Amount exceeds code limit")
        if row.max_percent is not None and percent is not None and percent > row.max_percent:
            raise AppError(status_code=403, title="Forbidden", detail="Percent exceeds code limit")

        row.redeemed_at = datetime.now(UTC)
        row.redeemed_by = principal.user_id
        row.redeemed_for_type = for_type
        row.redeemed_for_id = for_id
        self.session.flush()
        return row

    @staticmethod
    def constant_time_compare(a: str, b: str) -> bool:
        return hmac.compare_digest(a, b)
