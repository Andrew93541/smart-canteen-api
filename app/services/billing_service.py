"""Deterministic Decimal billing calculations and bill retrieval.

Rounding Rule:
All monetary amounts are quantized to two decimal places (Decimal("0.01")) using
ROUND_HALF_UP (standard commercial invoice rounding: 0.005 rounds up to 0.01).

Disclaimer:
Generating or retrieving a bill computes invoice amounts only; no payment processing
or settlement occurs in this system.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated

from fastapi import Depends

from app.models.billing import BillItemResponse, BillResponse
from app.models.order import OrderItemSnapshot, OrderResponse
from app.services.exceptions import ResourceNotFoundError
from app.storage.json_store import JsonStore, get_json_store

TAX_RATE = Decimal("0.05")  # 5% tax
DISCOUNT_RATE = Decimal("0.00")  # 0% discount
CURRENCY_QUANTUM = Decimal("0.01")
ROUNDING_RULE = ROUND_HALF_UP


def quantize_money(amount: Decimal) -> Decimal:
    """Round a Decimal monetary amount to 2 decimal places using ROUND_HALF_UP."""
    return amount.quantize(CURRENCY_QUANTUM, rounding=ROUNDING_RULE)


@dataclass(frozen=True)
class BillingTotals:
    """Calculated monetary summary for an order."""

    subtotal: Decimal
    tax_rate: Decimal
    tax_amount: Decimal
    discount: Decimal
    grand_total: Decimal


class BillingService:
    """Encapsulates canteen billing math and bill generation from order snapshots."""

    def __init__(self, store: JsonStore) -> None:
        self._store = store

    @staticmethod
    def calculate_line_total(unit_price: Decimal, quantity: int) -> Decimal:
        """Compute unit_price * quantity rounded to two decimal places."""
        return quantize_money(unit_price * Decimal(quantity))

    @staticmethod
    def calculate_totals(items: list[OrderItemSnapshot]) -> BillingTotals:
        """Compute subtotal, 5% tax, 0% discount, and grand total using Decimal."""
        raw_subtotal = sum((item.line_total for item in items), Decimal("0.00"))
        subtotal = quantize_money(raw_subtotal)
        tax_amount = quantize_money(subtotal * TAX_RATE)
        discount = quantize_money(subtotal * DISCOUNT_RATE)
        grand_total = quantize_money(subtotal + tax_amount - discount)
        return BillingTotals(
            subtotal=subtotal,
            tax_rate=TAX_RATE,
            tax_amount=tax_amount,
            discount=discount,
            grand_total=grand_total,
        )

    def get_bill(self, order_id: int) -> BillResponse:
        """Generate the itemized bill for a persisted order using its price snapshots."""
        for record in self._store.read_orders():
            if record.get("order_id") == order_id:
                order = OrderResponse.model_validate(record)
                bill_items = [
                    BillItemResponse(
                        item_id=item.item_id,
                        name=item.name,
                        price=item.price,
                        quantity=item.quantity,
                        line_total=item.line_total,
                    )
                    for item in order.items
                ]
                return BillResponse(
                    order_id=order.order_id,
                    student_name=order.student_name,
                    order_status=order.status,
                    created_at=order.created_at,
                    items=bill_items,
                    subtotal=order.subtotal,
                    tax_rate=TAX_RATE,
                    tax_amount=order.tax,
                    discount=order.discount,
                    grand_total=order.total,
                )
        raise ResourceNotFoundError(f"Order with ID {order_id} was not found.")


def get_billing_service(
    store: Annotated[JsonStore, Depends(get_json_store)],
) -> BillingService:
    """FastAPI dependency provider for BillingService."""
    return BillingService(store)
