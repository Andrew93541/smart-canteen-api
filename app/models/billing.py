"""Pydantic v2 response models for itemized order bills.

Note: A generated bill is an invoice calculation only and does NOT represent
payment processing or settlement.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.menu import TWO_PLACES, _coerce_currency_input, _reject_bool_int
from app.models.order import OrderStatus


class BillItemResponse(BaseModel):
    """Line-item description, snapshot unit price, quantity, and line total on a bill."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    item_id: int = Field(..., ge=1)
    name: str = Field(..., min_length=1, max_length=100, description="Item description captured at order time")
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


class BillResponse(BaseModel):
    """Complete itemized bill for an order (invoice calculation only; not a payment receipt)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    order_id: int = Field(..., ge=1)
    student_name: str = Field(..., min_length=1, max_length=100)
    order_status: OrderStatus
    created_at: datetime
    items: list[BillItemResponse] = Field(..., min_length=1)
    subtotal: Decimal = Field(..., ge=Decimal("0.00"), decimal_places=2, allow_inf_nan=False)
    tax_rate: Decimal = Field(..., ge=Decimal("0.00"), decimal_places=2, allow_inf_nan=False)
    tax_amount: Decimal = Field(..., ge=Decimal("0.00"), decimal_places=2, allow_inf_nan=False)
    discount: Decimal = Field(..., ge=Decimal("0.00"), decimal_places=2, allow_inf_nan=False)
    grand_total: Decimal = Field(..., ge=Decimal("0.00"), decimal_places=2, allow_inf_nan=False)

    @field_validator("order_id", mode="before")
    @classmethod
    def reject_boolean_order_id(cls, value: Any) -> Any:
        return _reject_bool_int(value)

    @field_validator("subtotal", "tax_rate", "tax_amount", "discount", "grand_total", mode="before")
    @classmethod
    def validate_amounts_input(cls, value: Any) -> Any:
        return _coerce_currency_input(value)

    @field_validator("subtotal", "tax_rate", "tax_amount", "discount", "grand_total", mode="after")
    @classmethod
    def normalize_amounts_scale(cls, value: Decimal) -> Decimal:
        return value.quantize(TWO_PLACES)
