"""Automated tests for Order models, OrderService DI, and /orders endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError

from app.models.order import OrderCreateRequest, OrderItemRequest, OrderStatus
from app.services.order_service import OrderService, get_order_service
from app.storage.json_store import JsonStore


def _seed_menu(client: TestClient) -> None:
    client.post("/menu", json={"item_id": 1, "name": "Masala Dosa", "price": "60.00", "available": True})
    client.post("/menu", json={"item_id": 2, "name": "Filter Coffee", "price": "20.00", "available": True})
    client.post("/menu", json={"item_id": 3, "name": "Mango Lassi", "price": "50.00", "available": False})


def test_order_model_validation() -> None:
    """OrderCreateRequest requires non-empty student_name and positive item quantities."""
    req = OrderCreateRequest(
        student_name="  Priya Sharma  ",
        items=[OrderItemRequest(item_id=1, quantity=2)],
    )
    assert req.student_name == "Priya Sharma"
    assert req.items[0].quantity == 2

    with pytest.raises(ValidationError):
        OrderCreateRequest(student_name="Priya", items=[])

    with pytest.raises(ValidationError):
        OrderCreateRequest(student_name="   ", items=[OrderItemRequest(item_id=1, quantity=1)])


def test_order_service_dependency_injection(store: JsonStore) -> None:
    """get_order_service returns an OrderService bound to the injected JsonStore."""
    service = get_order_service(store)
    assert isinstance(service, OrderService)


def test_create_retrieve_and_list_orders(client: TestClient) -> None:
    """POST /orders creates order in PLACED status with snapshots and totals; GET retrieves/lists."""
    _seed_menu(client)

    create_resp = client.post(
        "/orders",
        json={
            "student_name": "Aarav Patel",
            "items": [
                {"item_id": 1, "quantity": 2},
                {"item_id": 2, "quantity": 1},
            ],
        },
    )
    assert create_resp.status_code == 201
    body = create_resp.json()
    assert body["order_id"] == 1
    assert body["student_name"] == "Aarav Patel"
    assert body["status"] == OrderStatus.PLACED
    assert body["subtotal"] == "140.00"
    assert body["tax"] == "7.00"
    assert body["discount"] == "0.00"
    assert body["total"] == "147.00"
    assert "created_at" in body
    assert body["items"] == [
        {"item_id": 1, "name": "Masala Dosa", "price": "60.00", "quantity": 2, "line_total": "120.00"},
        {"item_id": 2, "name": "Filter Coffee", "price": "20.00", "quantity": 1, "line_total": "20.00"},
    ]

    get_resp = client.get("/orders/1")
    assert get_resp.status_code == 200
    assert get_resp.json()["order_id"] == 1

    second_resp = client.post(
        "/orders",
        json={"student_name": "Meera Nair", "items": [{"item_id": 2, "quantity": 2}]},
    )
    assert second_resp.status_code == 201
    assert second_resp.json()["order_id"] == 2

    list_resp = client.get("/orders")
    assert list_resp.status_code == 200
    assert [o["order_id"] for o in list_resp.json()] == [1, 2]


def test_update_order_status_and_status_validation(client: TestClient) -> None:
    """PATCH /orders/{id}/status updates allowed statuses, rejects invalid enums and terminal reopen."""
    _seed_menu(client)
    client.post("/orders", json={"student_name": "Karan", "items": [{"item_id": 1, "quantity": 1}]})

    for next_status in ("PREPARING", "READY", "COMPLETED"):
        patch_resp = client.patch("/orders/1/status", json={"status": next_status})
        assert patch_resp.status_code == 200
        assert patch_resp.json()["status"] == next_status

    # Invalid enum value -> 422
    invalid_resp = client.patch("/orders/1/status", json={"status": "DELIVERED"})
    assert invalid_resp.status_code == 422

    # Transition out of COMPLETED -> 400
    reopen_resp = client.patch("/orders/1/status", json={"status": "PREPARING"})
    assert reopen_resp.status_code == 400


def test_missing_order_id_returns_404(client: TestClient) -> None:
    """GET and PATCH on a non-existent order_id return 404."""
    assert client.get("/orders/999").status_code == 404
    assert client.patch("/orders/999/status", json={"status": "READY"}).status_code == 404


@pytest.mark.parametrize("bad_quantity", [0, -1, -50, True])
def test_invalid_order_quantity_returns_422(client: TestClient, bad_quantity: object) -> None:
    """Zero, negative, or boolean item quantities are rejected with 422."""
    _seed_menu(client)
    resp = client.post(
        "/orders",
        json={"student_name": "Riya", "items": [{"item_id": 1, "quantity": bad_quantity}]},
    )
    assert resp.status_code == 422


def test_unavailable_menu_item_returns_400(client: TestClient) -> None:
    """Ordering a menu item marked available=False returns 400 Bad Request."""
    _seed_menu(client)
    resp = client.post(
        "/orders",
        json={"student_name": "Riya", "items": [{"item_id": 3, "quantity": 1}]},
    )
    assert resp.status_code == 400
    assert "unavailable" in resp.json()["detail"].lower()


def test_missing_menu_item_in_order_returns_404(client: TestClient) -> None:
    """Ordering a non-existent menu item_id returns 404 Not Found."""
    _seed_menu(client)
    resp = client.post(
        "/orders",
        json={"student_name": "Riya", "items": [{"item_id": 404, "quantity": 1}]},
    )
    assert resp.status_code == 404


def test_empty_order_or_blank_student_name_returns_422(client: TestClient) -> None:
    """Orders with empty items array or blank student_name return 422."""
    _seed_menu(client)
    empty_items_resp = client.post("/orders", json={"student_name": "Riya", "items": []})
    assert empty_items_resp.status_code == 422

    blank_name_resp = client.post(
        "/orders",
        json={"student_name": "   ", "items": [{"item_id": 1, "quantity": 1}]},
    )
    assert blank_name_resp.status_code == 422
