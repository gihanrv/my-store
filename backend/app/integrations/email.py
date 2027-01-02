"""Transactional email adapters (log sink today; SES later)."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass

from app.core.config import Settings, get_settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EmailMessage:
    to_address: str
    subject: str
    body_text: str
    attachment_filename: str | None = None
    attachment_bytes: bytes | None = None


@dataclass(frozen=True)
class EmailSendResult:
    provider_message_id: str


class EmailSender:
    def send(self, message: EmailMessage) -> EmailSendResult:
        raise NotImplementedError


class LogEmailSender(EmailSender):
    def send(self, message: EmailMessage) -> EmailSendResult:
        message_id = f"log-{uuid.uuid4()}"
        logger.info(
            "invoice_email_logged to=%s subject=%s attachment=%s bytes=%s message_id=%s",
            message.to_address,
            message.subject,
            message.attachment_filename,
            len(message.attachment_bytes or b""),
            message_id,
        )
        return EmailSendResult(provider_message_id=message_id)


class SesEmailSender(EmailSender):
    def send(self, message: EmailMessage) -> EmailSendResult:
        raise AppError(
            status_code=501,
            title="Not Implemented",
            detail="SES email is not configured in this environment",
        )


def get_email_sender(settings: Settings | None = None) -> EmailSender:
    cfg = settings or get_settings()
    if cfg.email_mode == "log":
        return LogEmailSender()
    return SesEmailSender()
