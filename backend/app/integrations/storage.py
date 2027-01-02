"""Invoice PDF storage adapters (local filesystem today; S3 later)."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

from app.core.config import Settings, get_settings
from app.core.errors import AppError


@dataclass(frozen=True)
class StoredObject:
    bucket: str
    key: str
    sha256: str


class InvoiceStorage:
    def put_pdf(self, *, key: str, content: bytes) -> StoredObject:
        raise NotImplementedError

    def get_pdf(self, *, bucket: str, key: str) -> bytes:
        raise NotImplementedError

    def presign_get(self, *, bucket: str, key: str, ttl_seconds: int) -> str:
        raise NotImplementedError


class LocalInvoiceStorage(InvoiceStorage):
    """Stores PDFs under a local directory; download URLs are app-relative tokens."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.bucket = "local-invoices"

    def put_pdf(self, *, key: str, content: bytes) -> StoredObject:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        digest = hashlib.sha256(content).hexdigest()
        return StoredObject(bucket=self.bucket, key=key, sha256=digest)

    def get_pdf(self, *, bucket: str, key: str) -> bytes:
        _ = bucket
        path = self._path(key)
        if not path.is_file():
            raise AppError(status_code=404, title="Not Found", detail="Invoice PDF not found")
        return path.read_bytes()

    def presign_get(self, *, bucket: str, key: str, ttl_seconds: int) -> str:
        _ = bucket
        expires = int((datetime.now(UTC) + timedelta(seconds=ttl_seconds)).timestamp())
        # Local mode returns a relative API path; CloudFront/S3 later.
        return f"/v1/invoices/files/{quote(key, safe='/')}?expires={expires}"

    def _path(self, key: str) -> Path:
        safe = key.lstrip("/")
        return self.root / safe


class S3InvoiceStorage(InvoiceStorage):
    def put_pdf(self, *, key: str, content: bytes) -> StoredObject:
        raise AppError(
            status_code=501,
            title="Not Implemented",
            detail="S3 invoice storage is not configured in this environment",
        )

    def get_pdf(self, *, bucket: str, key: str) -> bytes:
        raise AppError(
            status_code=501,
            title="Not Implemented",
            detail="S3 invoice storage is not configured in this environment",
        )

    def presign_get(self, *, bucket: str, key: str, ttl_seconds: int) -> str:
        raise AppError(
            status_code=501,
            title="Not Implemented",
            detail="S3 invoice storage is not configured in this environment",
        )


def get_invoice_storage(settings: Settings | None = None) -> InvoiceStorage:
    cfg = settings or get_settings()
    if cfg.storage_mode == "local":
        return LocalInvoiceStorage(Path(cfg.invoice_local_dir))
    return S3InvoiceStorage()
