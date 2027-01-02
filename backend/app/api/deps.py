"""FastAPI dependencies."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_session_factory
from app.core.errors import AppError
from app.modules.auth.jwt import get_token_verifier
from app.modules.auth.principal import Principal
from app.modules.auth.service import AuthService

bearer_scheme = HTTPBearer(auto_error=False)


def get_db() -> Iterator[Session]:
    factory = get_session_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_current_settings() -> Settings:
    return get_settings()


def get_current_principal(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_current_settings)],
) -> Principal:
    _ = settings  # ensure settings loaded / safe mode checked
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError(status_code=401, title="Unauthorized", detail="Missing bearer token")

    verified = get_token_verifier().verify(credentials.credentials)
    principal = AuthService(session).resolve_principal(verified)
    request.state.principal = principal
    return principal


def require_permission(permission: str) -> Callable[..., Principal]:
    def _dependency(principal: Annotated[Principal, Depends(get_current_principal)]) -> Principal:
        principal.require_permission(permission)
        return principal

    return _dependency


DbSession = Annotated[Session, Depends(get_db)]
CurrentPrincipal = Annotated[Principal, Depends(get_current_principal)]
AppSettings = Annotated[Settings, Depends(get_current_settings)]
