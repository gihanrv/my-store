"""Current user profile."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentPrincipal
from app.modules.auth.schemas import MeResponse

router = APIRouter(prefix="/v1", tags=["auth"])


@router.get("/me", response_model=MeResponse)
def read_me(principal: CurrentPrincipal) -> MeResponse:
    return MeResponse(
        user_id=principal.user_id,
        email=principal.email,
        full_name=principal.full_name,
        is_staff=principal.is_staff,
        roles=sorted(principal.roles),
        permissions=sorted(principal.permissions),
        customer_id=principal.customer_id,
    )
