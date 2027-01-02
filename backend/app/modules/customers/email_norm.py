"""Email normalization helpers."""

from __future__ import annotations


def normalize_email(email: str | None) -> str | None:
    if email is None:
        return None
    cleaned = email.strip().lower()
    return cleaned or None
