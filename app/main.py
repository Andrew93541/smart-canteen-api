"""FastAPI application entrypoint, lifespan initialization, and domain error handlers."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.routes import bills_router, menu_router, orders_router
from app.services.exceptions import (
    BusinessRuleError,
    ResourceConflictError,
    ResourceNotFoundError,
)
from app.storage.json_store import JsonStore, StorageCorruptionError, get_json_store


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Initialize and validate JSON persistence files on application startup."""
    get_json_store().initialize()
    yield


def create_app() -> FastAPI:
    """Construct and configure the Smart Canteen FastAPI application."""
    application = FastAPI(
        title="Smart Canteen Ordering and Billing API",
        description=(
            "MCA Semester 1 — Case Study 02: JSON-backed Canteen Ordering and Billing API. "
            "Bills represent invoice calculations only; no payment processing is performed."
        ),
        version="0.2.0",
        lifespan=lifespan,
    )

    @application.exception_handler(ResourceNotFoundError)
    async def handle_not_found(_: Request, exc: ResourceNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @application.exception_handler(ResourceConflictError)
    async def handle_conflict(_: Request, exc: ResourceConflictError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": str(exc)},
        )

    @application.exception_handler(BusinessRuleError)
    async def handle_business_rule(_: Request, exc: BusinessRuleError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"detail": str(exc)},
        )

    @application.exception_handler(StorageCorruptionError)
    async def handle_storage_corruption(
        _: Request, exc: StorageCorruptionError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": str(exc)},
        )

    @application.get("/health", tags=["System"], summary="Check API and JSON storage health")
    def health_check(
        store: Annotated[JsonStore, Depends(get_json_store)],
    ) -> dict[str, int | str]:
        menu_items = store.read_menu()
        orders = store.read_orders()
        return {
            "status": "ok",
            "menu_count": len(menu_items),
            "order_count": len(orders),
        }

    application.include_router(menu_router)
    application.include_router(orders_router)
    application.include_router(bills_router)

    return application


app = create_app()
