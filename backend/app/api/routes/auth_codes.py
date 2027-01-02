"""Authorization code admin endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.deps import CurrentPrincipal, DbSession
from app.modules.auth.codes import AuthorizationCodeService
from app.modules.auth.schemas import (
    AuthorizationCodeCreateRequest,
    AuthorizationCodeCreateResponse,
    AuthorizationCodeListItem,
)

router = APIRouter(prefix="/v1/authorization-codes", tags=["authorization-codes"])


@router.post("", response_model=AuthorizationCodeCreateResponse)
def create_authorization_code(
    body: AuthorizationCodeCreateRequest,
    principal: CurrentPrincipal,
    session: DbSession,
) -> AuthorizationCodeCreateResponse:
    row, plaintext = AuthorizationCodeService(session).create(
        principal=principal,
        purpose=body.purpose,
        expires_at=body.expires_at,
        max_amount=body.max_amount,
        max_percent=body.max_percent,
    )
    return AuthorizationCodeCreateResponse(
        id=row.id,
        purpose=row.purpose,
        code=plaintext,
        expires_at=row.expires_at,
        max_amount=row.max_amount,
        max_percent=row.max_percent,
    )


@router.get("", response_model=list[AuthorizationCodeListItem])
def list_authorization_codes(
    principal: CurrentPrincipal,
    session: DbSession,
    limit: int = Query(default=50, ge=1, le=100),
) -> list[AuthorizationCodeListItem]:
    rows = AuthorizationCodeService(session).list_metadata(principal=principal, limit=limit)
    return [
        AuthorizationCodeListItem(
            id=row.id,
            purpose=row.purpose,
            expires_at=row.expires_at,
            redeemed_at=row.redeemed_at,
            max_amount=row.max_amount,
            max_percent=row.max_percent,
            created_at=row.created_at,
        )
        for row in rows
    ]
