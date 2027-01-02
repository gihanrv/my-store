"""Customer business services."""

from __future__ import annotations

import csv
import io
import uuid
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.enums import CustomerStatus, ImportJobStatus, ImportRowDecision
from app.core.errors import AppError
from app.models.customer import Customer
from app.models.import_job import ImportJob, ImportJobRow
from app.models.sales import Sale
from app.modules.audit.service import AuditService
from app.modules.auth.principal import Principal
from app.modules.customers.email_norm import normalize_email
from app.modules.customers.schemas import (
    CustomerCreate,
    CustomerSelfUpdate,
    CustomerUpdate,
)

DEFAULT_COLUMN_MAPPING = {
    "full_name": "full_name",
    "email": "email",
    "phone": "phone",
    "address_line1": "address_line1",
    "city": "city",
    "country": "country",
}


class CustomerService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditService(session)

    def _next_customer_number(self) -> str:
        count = self.session.scalar(select(func.count()).select_from(Customer)) or 0
        return f"CSHA-C-{count + 1:06d}"

    def create(self, principal: Principal, data: CustomerCreate) -> Customer:
        principal.require_permission("customers:write")
        email = normalize_email(str(data.email) if data.email else None)
        if email:
            existing = self.session.scalars(select(Customer).where(Customer.email == email)).first()
            if existing is not None:
                raise AppError(
                    status_code=409,
                    title="Conflict",
                    detail="A customer with this email already exists",
                )

        customer = Customer(
            customer_number=self._next_customer_number(),
            full_name=data.full_name,
            email=email,
            phone=data.phone.strip() if data.phone else None,
            address_line1=data.address_line1,
            address_line2=data.address_line2,
            city=data.city,
            region=data.region,
            postal_code=data.postal_code,
            country=data.country,
            status=CustomerStatus.ACTIVE.value,
            marketing_opt_in=data.marketing_opt_in,
            created_by=principal.user_id,
            updated_by=principal.user_id,
        )
        self.session.add(customer)
        try:
            self.session.flush()
        except IntegrityError as exc:
            raise AppError(
                status_code=409,
                title="Conflict",
                detail="Customer number or email conflict",
            ) from exc

        self.audit.record(
            principal=principal,
            action="customer.create",
            entity_type="customer",
            entity_id=customer.id,
            after={"customer_number": customer.customer_number, "email": customer.email},
        )
        return customer

    def get(self, principal: Principal, customer_id: uuid.UUID) -> Customer:
        customer = self.session.get(Customer, customer_id)
        if customer is None:
            raise AppError(status_code=404, title="Not Found", detail="Customer not found")
        principal.require_customer_access(customer.id)
        return customer

    def search(
        self,
        principal: Principal,
        *,
        q: str | None,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Customer], int]:
        if principal.is_customer_only():
            if principal.customer_id is None:
                return [], 0
            customer = self.get(principal, principal.customer_id)
            return [customer], 1

        principal.require_permission("customers:read")
        stmt = select(Customer)
        count_stmt = select(func.count()).select_from(Customer)
        if status:
            stmt = stmt.where(Customer.status == status)
            count_stmt = count_stmt.where(Customer.status == status)
        if q:
            pattern = f"%{q.strip()}%"
            filt = or_(
                Customer.full_name.ilike(pattern),
                Customer.email.ilike(pattern),
                Customer.phone.ilike(pattern),
                Customer.customer_number.ilike(pattern),
            )
            stmt = stmt.where(filt)
            count_stmt = count_stmt.where(filt)

        total = int(self.session.scalar(count_stmt) or 0)
        rows = list(
            self.session.scalars(
                stmt.order_by(Customer.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return rows, total

    def update(
        self,
        principal: Principal,
        customer_id: uuid.UUID,
        data: CustomerUpdate | CustomerSelfUpdate,
    ) -> Customer:
        customer = self.session.get(Customer, customer_id)
        if customer is None:
            raise AppError(status_code=404, title="Not Found", detail="Customer not found")

        if principal.is_customer_only():
            if not isinstance(data, CustomerSelfUpdate):
                raise AppError(status_code=403, title="Forbidden", detail="Insufficient permissions")
            principal.require_customer_access(customer.id)
            updates = data.model_dump(exclude_unset=True)
        else:
            principal.require_permission("customers:write")
            updates = data.model_dump(exclude_unset=True)
            if "email" in updates and updates["email"] is not None:
                updates["email"] = normalize_email(str(updates["email"]))
                conflict = self.session.scalars(
                    select(Customer).where(
                        Customer.email == updates["email"], Customer.id != customer.id
                    )
                ).first()
                if conflict is not None:
                    raise AppError(
                        status_code=409,
                        title="Conflict",
                        detail="A customer with this email already exists",
                    )

        before = {"full_name": customer.full_name, "email": customer.email, "status": customer.status}
        for key, value in updates.items():
            setattr(customer, key, value)
        customer.updated_by = principal.user_id
        self.session.flush()
        self.audit.record(
            principal=principal,
            action="customer.update",
            entity_type="customer",
            entity_id=customer.id,
            before=before,
            after={"full_name": customer.full_name, "email": customer.email, "status": customer.status},
        )
        return customer

    def purchases(
        self, principal: Principal, customer_id: uuid.UUID
    ) -> list[Sale]:
        self.get(principal, customer_id)
        if not principal.is_customer_only():
            principal.require_permission("customers:read")
        return list(
            self.session.scalars(
                select(Sale)
                .where(Sale.customer_id == customer_id)
                .order_by(Sale.created_at.desc())
                .limit(100)
            ).all()
        )

    def export_rows(
        self, principal: Principal, *, status: str | None = None
    ) -> list[Customer]:
        principal.require_permission("customers:export")
        stmt = select(Customer).order_by(Customer.customer_number.asc())
        if status:
            stmt = stmt.where(Customer.status == status)
        return list(self.session.scalars(stmt).all())

    def create_import_job(
        self,
        principal: Principal,
        *,
        source_filename: str,
        csv_text: str,
        column_mapping: dict[str, str] | None,
    ) -> ImportJob:
        principal.require_permission("customers:import")
        mapping = column_mapping or DEFAULT_COLUMN_MAPPING
        job = ImportJob(
            status=ImportJobStatus.UPLOADED.value,
            source_filename=source_filename,
            column_mapping=mapping,
            created_by=principal.user_id,
        )
        self.session.add(job)
        self.session.flush()

        reader = csv.DictReader(io.StringIO(csv_text))
        if reader.fieldnames is None:
            raise AppError(status_code=422, title="Validation Error", detail="CSV has no header row")

        for index, raw in enumerate(reader, start=1):
            mapped = self._map_row(raw, mapping)
            self.session.add(
                ImportJobRow(
                    job_id=job.id,
                    row_number=index,
                    raw_data={"source": raw, "mapped": mapped},
                )
            )
        self.session.flush()
        self.audit.record(
            principal=principal,
            action="customer.import.upload",
            entity_type="import_job",
            entity_id=job.id,
            after={"filename": source_filename},
        )
        return job

    def preview_import(self, principal: Principal, job_id: uuid.UUID) -> ImportJob:
        principal.require_permission("customers:import")
        job = self.session.get(ImportJob, job_id)
        if job is None:
            raise AppError(status_code=404, title="Not Found", detail="Import job not found")

        rows = list(
            self.session.scalars(
                select(ImportJobRow)
                .where(ImportJobRow.job_id == job.id)
                .order_by(ImportJobRow.row_number.asc())
            ).all()
        )
        create_count = 0
        skip_count = 0
        error_count = 0
        preview_rows: list[dict[str, Any]] = []
        seen_emails: set[str] = set()

        for row in rows:
            mapped = (row.raw_data or {}).get("mapped", {})
            decision, detail, matched_id = self._classify_import_row(mapped)
            email = mapped.get("email")
            if (
                decision == ImportRowDecision.CREATE.value
                and isinstance(email, str)
                and email in seen_emails
            ):
                decision = ImportRowDecision.SKIP_DUPLICATE.value
                detail = "Duplicate email within import file — left unchanged"
                matched_id = None
            if decision == ImportRowDecision.CREATE.value and isinstance(email, str):
                seen_emails.add(email)
            row.decision = decision
            row.decision_detail = detail
            row.matched_customer_id = matched_id
            if decision == ImportRowDecision.CREATE.value:
                create_count += 1
            elif decision == ImportRowDecision.SKIP_DUPLICATE.value:
                skip_count += 1
            else:
                error_count += 1
            preview_rows.append(
                {
                    "row_number": row.row_number,
                    "decision": decision,
                    "detail": detail,
                    "mapped": mapped,
                    "matched_customer_id": str(matched_id) if matched_id else None,
                }
            )

        job.status = ImportJobStatus.PREVIEWED.value
        job.preview_stats = {
            "total_rows": len(rows),
            "create": create_count,
            "skip_duplicate": skip_count,
            "error": error_count,
        }
        job.error_report = {"rows": [r for r in preview_rows if r["decision"] == "ERROR"]}
        self.session.flush()
        # Attach preview rows for response convenience (not persisted as column)
        job.preview_stats = {**job.preview_stats, "preview_rows": preview_rows}
        return job

    def commit_import(self, principal: Principal, job_id: uuid.UUID) -> ImportJob:
        principal.require_permission("customers:import")
        job = self.session.get(ImportJob, job_id)
        if job is None:
            raise AppError(status_code=404, title="Not Found", detail="Import job not found")
        if job.status != ImportJobStatus.PREVIEWED.value:
            raise AppError(
                status_code=409,
                title="Conflict",
                detail="Import job must be previewed before commit",
            )

        rows = list(
            self.session.scalars(
                select(ImportJobRow)
                .where(ImportJobRow.job_id == job.id)
                .order_by(ImportJobRow.row_number.asc())
            ).all()
        )
        created = 0
        for row in rows:
            if row.decision != ImportRowDecision.CREATE.value:
                continue
            mapped = (row.raw_data or {}).get("mapped", {})
            # Re-check duplicate at commit time; never overwrite existing customers.
            decision, detail, matched_id = self._classify_import_row(mapped)
            if decision != ImportRowDecision.CREATE.value:
                row.decision = decision
                row.decision_detail = detail
                row.matched_customer_id = matched_id
                continue
            customer = Customer(
                customer_number=self._next_customer_number(),
                full_name=str(mapped["full_name"]).strip(),
                email=normalize_email(mapped.get("email")),
                phone=(str(mapped["phone"]).strip() if mapped.get("phone") else None),
                address_line1=mapped.get("address_line1"),
                city=mapped.get("city"),
                country=mapped.get("country"),
                status=CustomerStatus.ACTIVE.value,
                marketing_opt_in=False,
                created_by=principal.user_id,
                updated_by=principal.user_id,
            )
            self.session.add(customer)
            self.session.flush()
            created += 1

        job.status = ImportJobStatus.COMMITTED.value
        stats = dict(job.preview_stats or {})
        stats["committed_creates"] = created
        # Drop bulky preview payload from stored stats
        stats.pop("preview_rows", None)
        job.preview_stats = stats
        self.audit.record(
            principal=principal,
            action="customer.import.commit",
            entity_type="import_job",
            entity_id=job.id,
            after={"created": created},
        )
        # Never create Cognito/login credentials from import.
        return job

    def _map_row(self, raw: dict[str, str | None], mapping: dict[str, str]) -> dict[str, Any]:
        mapped: dict[str, Any] = {}
        for target, source in mapping.items():
            mapped[target] = (raw.get(source) or "").strip() or None
        if mapped.get("email"):
            mapped["email"] = normalize_email(str(mapped["email"]))
        return mapped

    def _classify_import_row(
        self, mapped: dict[str, Any]
    ) -> tuple[str, str, uuid.UUID | None]:
        full_name = mapped.get("full_name")
        if not full_name:
            return ImportRowDecision.ERROR.value, "full_name is required", None
        email = mapped.get("email")
        if email:
            existing = self.session.scalars(select(Customer).where(Customer.email == email)).first()
            if existing is not None:
                return (
                    ImportRowDecision.SKIP_DUPLICATE.value,
                    "Duplicate email — existing customer left unchanged",
                    existing.id,
                )
        return ImportRowDecision.CREATE.value, "Will create customer", None
