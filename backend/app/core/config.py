"""Application settings loaded from environment."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "cerridwen-management-api"
    environment: str = "local"
    database_url: str = "postgresql+psycopg://reiki:reiki@localhost:5432/reiki"
    db_echo: bool = False

    # Auth: "cognito" for real JWKS validation; "test" only for local/automated tests.
    auth_mode: str = "cognito"
    cognito_region: str = "ap-southeast-1"
    cognito_user_pool_id: str = ""
    cognito_app_client_id: str = ""
    cognito_expected_token_use: str = "access"  # access | id
    auth_test_secret: str = "local-test-only-change-me"
    auth_test_issuer: str = "https://local-test-issuer/"
    auth_test_audience: str = "local-test-client"

    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "https://app.cerridwenhealing.com",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )
    origin_verify_header: str = "X-Origin-Verify"
    origin_verify_secret: str = ""
    origin_verify_enforced: bool = False

    # Invoice adapters: local/log/sync for code+tests; s3/ses/sqs wired in infra phase.
    storage_mode: str = "local"
    email_mode: str = "log"
    queue_mode: str = "sync"
    invoice_local_dir: str = ".local/invoices"
    invoice_presign_ttl_seconds: int = 300
    email_from_address: str = "noreply@cerridwenhealing.com"

    @field_validator("auth_mode")
    @classmethod
    def validate_auth_mode(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"cognito", "test"}:
            raise ValueError("auth_mode must be 'cognito' or 'test'")
        return normalized

    @field_validator("storage_mode")
    @classmethod
    def validate_storage_mode(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"local", "s3"}:
            raise ValueError("storage_mode must be 'local' or 's3'")
        return normalized

    @field_validator("email_mode")
    @classmethod
    def validate_email_mode(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"log", "ses"}:
            raise ValueError("email_mode must be 'log' or 'ses'")
        return normalized

    @field_validator("queue_mode")
    @classmethod
    def validate_queue_mode(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"sync", "sqs"}:
            raise ValueError("queue_mode must be 'sync' or 'sqs'")
        return normalized

    @property
    def cognito_issuer(self) -> str:
        return (
            f"https://cognito-idp.{self.cognito_region}.amazonaws.com/{self.cognito_user_pool_id}"
        )

    @property
    def cognito_jwks_url(self) -> str:
        return f"{self.cognito_issuer}/.well-known/jwks.json"

    def ensure_safe_auth_mode(self) -> None:
        if self.auth_mode == "test" and self.environment.lower() in {"prod", "production", "staging"}:
            raise RuntimeError("auth_mode=test is forbidden in staging/production")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_safe_auth_mode()
    return settings


def reset_settings_cache() -> None:
    get_settings.cache_clear()
