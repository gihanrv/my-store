"""Customer CSV import jobs."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import ImportJobStatus
from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.customer import Customer
    from app.models.user import User


class ImportJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "import_jobs"

    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ImportJobStatus.UPLOADED.value, index=True
    )
    source_filename: Mapped[str] = mapped_column(Text, nullable=False)
    s3_bucket: Mapped[str | None] = mapped_column(Text)
    s3_key: Mapped[str | None] = mapped_column(Text)
    column_mapping: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    preview_stats: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error_report: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )

    rows: Mapped[list[ImportJobRow]] = relationship("ImportJobRow", back_populates="job")
    creator: Mapped[User | None] = relationship("User")


class ImportJobRow(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "import_job_rows"

    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("import_jobs.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    decision: Mapped[str | None] = mapped_column(String(32))
    decision_detail: Mapped[str | None] = mapped_column(Text)
    matched_customer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("customers.id", ondelete="SET NULL")
    )

    job: Mapped[ImportJob] = relationship("ImportJob", back_populates="rows")
    matched_customer: Mapped[Customer | None] = relationship("Customer")
