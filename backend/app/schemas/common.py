"""Shared response envelopes."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Page[T](BaseModel):
    data: list[T]
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total: int = Field(ge=0)
