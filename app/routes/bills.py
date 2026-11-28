"""HTTP route definitions for order bill retrieval."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, status

from app.models.billing import BillResponse
from app.services.billing_service import BillingService, get_billing_service

router = APIRouter(prefix="/bills", tags=["Bills"])


@router.get(
    "/{order_id}",
    response_model=BillResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve the itemized bill for an order",
    description=(
        "Computes and returns the itemized bill from the order's historical item/price "
        "snapshots (5% tax, 0% discount, ROUND_HALF_UP to 2 decimals). "
        "Note: This bill is an invoice calculation only and does NOT indicate payment completion."
    ),
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Order not found"},
    },
)
def get_order_bill(
    order_id: Annotated[int, Path(ge=1, description="Unique order ID")],
    service: Annotated[BillingService, Depends(get_billing_service)],
) -> BillResponse:
    return service.get_bill(order_id)
