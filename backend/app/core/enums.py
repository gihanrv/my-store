"""Domain enumerations persisted as constrained TEXT values."""

from __future__ import annotations

from enum import StrEnum


class UserStatus(StrEnum):
    ACTIVE = "ACTIVE"
    DISABLED = "DISABLED"


class RoleCode(StrEnum):
    SYSTEM_OWNER = "SYSTEM_OWNER"
    ADMIN = "ADMIN"
    FRONT_DESK = "FRONT_DESK"
    ACCOUNTANT = "ACCOUNTANT"
    CUSTOMER = "CUSTOMER"


class CustomerStatus(StrEnum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    ARCHIVED = "ARCHIVED"


class CatalogStatus(StrEnum):
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"


class UnitType(StrEnum):
    UNIT_BASED = "UNIT_BASED"
    WEIGHT_BASED = "WEIGHT_BASED"
    SERVICE = "SERVICE"


class InventoryMovementType(StrEnum):
    RECEIPT = "RECEIPT"
    SALE = "SALE"
    ADJUSTMENT = "ADJUSTMENT"
    REVERSAL = "REVERSAL"


class SaleStatus(StrEnum):
    DRAFT = "DRAFT"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class SaleType(StrEnum):
    STANDARD = "STANDARD"
    CUSTOM_BRACELET = "CUSTOM_BRACELET"


class PaymentMethod(StrEnum):
    CASH = "CASH"
    CARD_TERMINAL = "CARD_TERMINAL"
    BANK_TRANSFER = "BANK_TRANSFER"
    OTHER = "OTHER"


class ReconciliationStatus(StrEnum):
    UNRECONCILED = "UNRECONCILED"
    RECONCILED = "RECONCILED"
    DISPUTED = "DISPUTED"


class RefundStatus(StrEnum):
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"


class InvoiceStatus(StrEnum):
    PENDING_GENERATION = "PENDING_GENERATION"
    GENERATED = "GENERATED"
    EMAIL_QUEUED = "EMAIL_QUEUED"
    EMAIL_SENT = "EMAIL_SENT"
    EMAIL_FAILED = "EMAIL_FAILED"


class AuthorizationCodePurpose(StrEnum):
    DISCOUNT = "DISCOUNT"
    REFUND = "REFUND"


class ImportJobStatus(StrEnum):
    UPLOADED = "UPLOADED"
    VALIDATED = "VALIDATED"
    PREVIEWED = "PREVIEWED"
    COMMITTED = "COMMITTED"
    FAILED = "FAILED"


class ImportRowDecision(StrEnum):
    CREATE = "CREATE"
    SKIP_DUPLICATE = "SKIP_DUPLICATE"
    ERROR = "ERROR"


class NotificationChannel(StrEnum):
    EMAIL = "EMAIL"


class NotificationPurpose(StrEnum):
    INVOICE_DELIVERY = "INVOICE_DELIVERY"


class NotificationStatus(StrEnum):
    QUEUED = "QUEUED"
    SENT = "SENT"
    FAILED = "FAILED"


class TaxMode(StrEnum):
    INCLUSIVE_NO_BREAKDOWN = "INCLUSIVE_NO_BREAKDOWN"
