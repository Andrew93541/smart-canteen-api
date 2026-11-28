"""HTTP route definitions for order creation, retrieval, and status updates."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, status

from app.models.order import OrderCreateRequest, OrderResponse, OrderStatusUpdateRequest
from app.services.order_service import OrderService, get_order_service

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.post(
    "",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Place a new canteen order",
    responses={
        status.HTTP_400_BAD_REQUEST: {"description": "Ordered menu item is unavailable"},
        status.HTTP_404_NOT_FOUND: {"description": "Ordered menu item does not exist"},
    },
)
def create_order(
    payload: OrderCreateRequest,
    service: Annotated[OrderService, Depends(get_order_service)],
) -> OrderResponse:
    return service.create_order(payload)


@router.get(
    "",
    response_model=list[OrderResponse],
    status_code=status.HTTP_200_OK,
    summary="List all canteen orders",
)
def list_orders(
    service: Annotated[OrderService, Depends(get_order_service)],
) -> list[OrderResponse]:
    return service.list_orders()


@router.get(
    "/{order_id}",
    response_model=OrderResponse,
    status_code=status.HTTP_200_OK,
    summary="Get an order by ID",
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Order not found"},
    },
)
def get_order(
    order_id: Annotated[int, Path(ge=1, description="Unique order ID")],
    service: Annotated[OrderService, Depends(get_order_service)],
) -> OrderResponse:
    return service.get_order(order_id)


@router.patch(
    "/{order_id}/status",
    response_model=OrderResponse,
    status_code=status.HTTP_200_OK,
    summary="Update order status",
    responses={
        status.HTTP_400_BAD_REQUEST: {"description": "Invalid transition from terminal status"},
        status.HTTP_404_NOT_FOUND: {"description": "Order not found"},
    },
)
def update_order_status(
    order_id: Annotated[int, Path(ge=1, description="Unique order ID")],
    payload: OrderStatusUpdateRequest,
    service: Annotated[OrderService, Depends(get_order_service)],
) -> OrderResponse:
    return service.update_status(order_id, payload)
