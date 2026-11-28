"""Business logic service for canteen order creation, retrieval, and status updates."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends

from app.models.menu import MenuItemResponse
from app.models.order import (
    OrderCreateRequest,
    OrderItemSnapshot,
    OrderResponse,
    OrderStatus,
    OrderStatusUpdateRequest,
)
from app.services.billing_service import BillingService
from app.services.exceptions import BusinessRuleError, ResourceNotFoundError
from app.storage.json_store import JsonStore, get_json_store

TERMINAL_STATUSES = frozenset({OrderStatus.COMPLETED, OrderStatus.CANCELLED})


class OrderService:
    """Encapsulates order validation, snapshotting, persistence, and status updates."""

    def __init__(
        self,
        store: JsonStore,
        billing_service: BillingService | None = None,
    ) -> None:
        self._store = store
        self._billing = billing_service or BillingService(store)

    def create_order(self, payload: OrderCreateRequest) -> OrderResponse:
        """Validate items against menu, snapshot names/prices, compute totals, and persist."""
        with self._store.lock:
            menu_by_id = {
                int(record["item_id"]): MenuItemResponse.model_validate(record)
                for record in self._store.read_menu()
            }

            # Merge duplicate item_ids in a single order while preserving request order.
            merged_quantities: dict[int, int] = {}
            for requested in payload.items:
                merged_quantities[requested.item_id] = (
                    merged_quantities.get(requested.item_id, 0) + requested.quantity
                )

            snapshots: list[OrderItemSnapshot] = []
            for item_id, quantity in merged_quantities.items():
                menu_item = menu_by_id.get(item_id)
                if menu_item is None:
                    raise ResourceNotFoundError(
                        f"Menu item with ID {item_id} does not exist."
                    )
                if not menu_item.available:
                    raise BusinessRuleError(
                        f"Menu item '{menu_item.name}' (ID {item_id}) is currently unavailable."
                    )
                line_total = self._billing.calculate_line_total(menu_item.price, quantity)
                snapshots.append(
                    OrderItemSnapshot(
                        item_id=menu_item.item_id,
                        name=menu_item.name,
                        price=menu_item.price,
                        quantity=quantity,
                        line_total=line_total,
                    )
                )

            totals = self._billing.calculate_totals(snapshots)
            existing_orders = self._store.read_orders()
            next_order_id = (
                max((int(record["order_id"]) for record in existing_orders), default=0) + 1
            )

            created_order = OrderResponse(
                order_id=next_order_id,
                student_name=payload.student_name,
                items=snapshots,
                status=OrderStatus.PLACED,
                subtotal=totals.subtotal,
                tax=totals.tax_amount,
                discount=totals.discount,
                total=totals.grand_total,
                created_at=datetime.now(UTC),
            )
            existing_orders.append(created_order.model_dump(mode="json"))
            self._store.write_orders(existing_orders)
            return created_order

    def list_orders(self) -> list[OrderResponse]:
        """Return all persisted orders sorted by order_id."""
        records = self._store.read_orders()
        orders = [OrderResponse.model_validate(record) for record in records]
        return sorted(orders, key=lambda order: order.order_id)

    def get_order(self, order_id: int) -> OrderResponse:
        """Retrieve a single order by ID or raise ResourceNotFoundError."""
        for record in self._store.read_orders():
            if record.get("order_id") == order_id:
                return OrderResponse.model_validate(record)
        raise ResourceNotFoundError(f"Order with ID {order_id} was not found.")

    def update_status(
        self,
        order_id: int,
        payload: OrderStatusUpdateRequest,
    ) -> OrderResponse:
        """Update an order's lifecycle status, guarding terminal states."""
        with self._store.lock:
            records = self._store.read_orders()
            for index, record in enumerate(records):
                if record.get("order_id") == order_id:
                    current = OrderResponse.model_validate(record)
                    if current.status in TERMINAL_STATUSES and payload.status != current.status:
                        raise BusinessRuleError(
                            f"Cannot transition order {order_id} from terminal status "
                            f"{current.status} to {payload.status}."
                        )
                    updated = current.model_copy(update={"status": payload.status})
                    records[index] = updated.model_dump(mode="json")
                    self._store.write_orders(records)
                    return updated
        raise ResourceNotFoundError(f"Order with ID {order_id} was not found.")


def get_order_service(
    store: Annotated[JsonStore, Depends(get_json_store)],
) -> OrderService:
    """FastAPI dependency provider for OrderService."""
    return OrderService(store)
