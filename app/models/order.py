"""Pydantic v2 request and response models for customer orders."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.menu import TWO_PLACES, _coerce_currency_input, _reject_bool_int


class OrderStatus(StrEnum):
    """Allowed lifecycle states for a canteen order."""

    PLACED = "PLACED"
    PREPARING = "PREPARING"
    READY = "READY"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class OrderItemRequest(BaseModel):
    """Requested menu item and quantity when placing an order."""

    model_config = ConfigDict(extra="forbid")

    item_id: int = Field(..., ge=1, description="Menu item identifier")
    quantity: int = Field(..., ge=1, le=1000, description="Positive quantity ordered")

    @field_validator("item_id", "quantity", mode="before")
    @classmethod
    def reject_boolean_numbers(cls, value: Any) -> Any:
        return _reject_bool_int(value)


class OrderCreateRequest(BaseModel):
    """Request payload for placing a new order (POST /orders)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    student_name: str = Field(..., min_length=1, max_length=100, description="Name of the student ordering")
    items: list[OrderItemRequest] = Field(..., min_length=1, description="At least one ordered menu item")


class OrderStatusUpdateRequest(BaseModel):
    """Request payload for updating an order's lifecycle status (PATCH /orders/{order_id}/status)."""

    model_config = ConfigDict(extra="forbid")

    status: OrderStatus


class OrderItemSnapshot(BaseModel):
    """Immutable snapshot of an ordered item's name, unit price, quantity, and line total."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    item_id: int = Field(..., ge=1)
    name: str = Field(..., min_length=1, max_length=100)
    price: Decimal = Field(..., gt=Decimal("0"), decimal_places=2, allow_inf_nan=False)
    quantity: int = Field(..., ge=1)
    line_total: Decimal = Field(..., gt=Decimal("0"), decimal_places=2, allow_inf_nan=False)

    @field_validator("item_id", "quantity", mode="before")
    @classmethod
    def reject_boolean_ints(cls, value: Any) -> Any:
        return _reject_bool_int(value)

    @field_validator("price", "line_total", mode="before")
    @classmethod
    def validate_money_inputs(cls, value: Any) -> Any:
        return _coerce_currency_input(value)

    @field_validator("price", "line_total", mode="after")
    @classmethod
    def normalize_money_scale(cls, value: Decimal) -> Decimal:
        return value.quantize(TWO_PLACES)


class OrderResponse(BaseModel):
    """Complete persisted order representation returned by Order endpoints."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    order_id: int = Field(..., ge=1)
    student_name: str = Field(..., min_length=1, max_length=100)
    items: list[OrderItemSnapshot] = Field(..., min_length=1)
    status: OrderStatus = Field(default=OrderStatus.PLACED)
    subtotal: Decimal = Field(..., ge=Decimal("0.00"), decimal_places=2, allow_inf_nan=False)
    tax: Decimal = Field(..., ge=Decimal("0.00"), decimal_places=2, allow_inf_nan=False)
    discount: Decimal = Field(..., ge=Decimal("0.00"), decimal_places=2, allow_inf_nan=False)
    total: Decimal = Field(..., ge=Decimal("0.00"), decimal_places=2, allow_inf_nan=False)
    created_at: datetime

    @field_validator("order_id", mode="before")
    @classmethod
    def reject_boolean_order_id(cls, value: Any) -> Any:
        return _reject_bool_int(value)

    @field_validator("subtotal", "tax", "discount", "total", mode="before")
    @classmethod
    def validate_totals_input(cls, value: Any) -> Any:
        return _coerce_currency_input(value)

    @field_validator("subtotal", "tax", "discount", "total", mode="after")
    @classmethod
    def normalize_totals_scale(cls, value: Decimal) -> Decimal:
        return value.quantize(TWO_PLACES)
