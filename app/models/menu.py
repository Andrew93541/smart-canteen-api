"""Pydantic v2 request and response models for canteen menu items."""

from __future__ import annotations

from decimal import Decimal
import math
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

TWO_PLACES = Decimal("0.01")


def _coerce_currency_input(value: Any) -> Any:
    """Reject booleans and non-finite floats; convert finite floats via string."""
    if isinstance(value, bool):
        raise ValueError("Boolean is not a valid monetary value.")
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Monetary value must be finite.")
        return str(value)
    return value


def _reject_bool_int(value: Any) -> Any:
    """Prevent Python booleans from coercing into integers."""
    if isinstance(value, bool):
        raise ValueError("Boolean is not a valid integer identifier.")
    return value


class _MenuFieldsMixin(BaseModel):
    """Shared validated fields for menu creation, update, and response models."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(..., min_length=1, max_length=100, description="Menu item display name")
    price: Decimal = Field(
        ...,
        gt=Decimal("0"),
        decimal_places=2,
        allow_inf_nan=False,
        description="Positive unit price with up to 2 decimal places",
    )
    available: bool = Field(default=True, description="Whether the item can currently be ordered")

    @field_validator("price", mode="before")
    @classmethod
    def validate_price_input(cls, value: Any) -> Any:
        return _coerce_currency_input(value)

    @field_validator("price", mode="after")
    @classmethod
    def normalize_price_scale(cls, value: Decimal) -> Decimal:
        return value.quantize(TWO_PLACES)


class MenuItemCreate(_MenuFieldsMixin):
    """Request payload for creating a new menu item (POST /menu)."""

    item_id: int = Field(..., ge=1, description="Unique positive integer identifier")

    @field_validator("item_id", mode="before")
    @classmethod
    def validate_item_id(cls, value: Any) -> Any:
        return _reject_bool_int(value)


class MenuItemUpdate(_MenuFieldsMixin):
    """Request payload for updating an existing menu item (PUT /menu/{item_id})."""

    available: bool = Field(..., description="Whether the item can currently be ordered")


class MenuItemResponse(_MenuFieldsMixin):
    """Response representation of a persisted menu item."""

    item_id: int = Field(..., ge=1, description="Unique positive integer identifier")

    @field_validator("item_id", mode="before")
    @classmethod
    def validate_item_id(cls, value: Any) -> Any:
        return _reject_bool_int(value)
