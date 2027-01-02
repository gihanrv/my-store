"""Aggregate API routers."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import (
    auth_codes,
    customers,
    dev_auth,
    expenses,
    health,
    inventory,
    invoices,
    me,
    payments,
    products,
    reports,
    sales,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(me.router)
api_router.include_router(dev_auth.router)
api_router.include_router(auth_codes.router)
api_router.include_router(reports.router)
api_router.include_router(customers.router)
api_router.include_router(products.router)
api_router.include_router(inventory.router)
api_router.include_router(sales.router)
api_router.include_router(invoices.router)
api_router.include_router(expenses.router)
api_router.include_router(payments.router)
