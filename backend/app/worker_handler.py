"""SQS worker Lambda entrypoint for invoice generation/delivery."""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

from app.core.config import get_settings
from app.core.db import get_session_factory, reset_engine
from app.modules.invoices.worker import process_invoice

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Process SQS records whose body contains {"invoice_id": "<uuid>"}."""
    _ = context
    settings = get_settings()
    settings.ensure_safe_auth_mode()
    reset_engine()
    session_factory = get_session_factory()

    failures: list[dict[str, str]] = []
    for record in event.get("Records", []):
        message_id = str(record.get("messageId", ""))
        try:
            body = json.loads(record.get("body") or "{}")
            invoice_id = uuid.UUID(str(body["invoice_id"]))
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            logger.exception("Invalid worker message id=%s", message_id)
            failures.append({"itemIdentifier": message_id, "error": str(exc)})
            continue

        session = session_factory()
        try:
            process_invoice(session, invoice_id)
            session.commit()
            logger.info("Processed invoice %s", invoice_id)
        except Exception as exc:  # noqa: BLE001 — report batch item failure to SQS
            session.rollback()
            logger.exception("Failed invoice %s", invoice_id)
            failures.append({"itemIdentifier": message_id, "error": str(exc)})
        finally:
            session.close()

    # Partial batch failure response for SQS event source mapping.
    return {"batchItemFailures": [{"itemIdentifier": f["itemIdentifier"]} for f in failures]}
