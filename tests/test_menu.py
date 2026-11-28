"""Automated tests for Menu models, MenuService DI, and /menu CRUD endpoints."""

from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError

from app.models.menu import MenuItemCreate, MenuItemResponse
from app.services.menu_service import MenuService, get_menu_service
from app.storage.json_store import JsonStore


def test_menu_item_model_validation() -> None:
    """MenuItemCreate validates positive 2-decimal prices, strips names, and rejects extra/bool fields."""
    item = MenuItemCreate(item_id=1, name="  Veg Sandwich  ", price=Decimal("45.5"), available=True)
    assert item.name == "Veg Sandwich"
    assert item.price == Decimal("45.50")
    assert item.available is True

    for invalid_price in (Decimal("0"), Decimal("-10.00"), "12.999", True):
        with pytest.raises(ValidationError):
            MenuItemCreate(item_id=1, name="Invalid", price=invalid_price)  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        MenuItemCreate(item_id=True, name="Bool ID", price=Decimal("20.00"))  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        MenuItemResponse(item_id=1, name="Extra", price=Decimal("10.00"), available=True, extra_key="x")  # type: ignore[call-arg]


def test_menu_service_dependency_injection(store: JsonStore) -> None:
    """get_menu_service returns a MenuService bound to the injected JsonStore."""
    service = get_menu_service(store)
    assert isinstance(service, MenuService)


def test_create_list_and_retrieve_menu_items(client: TestClient) -> None:
    """POST /menu creates items (201), GET /menu lists sorted items (200), GET /menu/{id} retrieves one."""
    r1 = client.post("/menu", json={"item_id": 2, "name": "Cold Coffee", "price": "55.00", "available": True})
    r2 = client.post("/menu", json={"item_id": 1, "name": "Masala Dosa", "price": 60, "available": True})

    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r2.json() == {"item_id": 1, "name": "Masala Dosa", "price": "60.00", "available": True}

    list_resp = client.get("/menu")
    assert list_resp.status_code == 200
    assert [item["item_id"] for item in list_resp.json()] == [1, 2]

    single_resp = client.get("/menu/1")
    assert single_resp.status_code == 200
    assert single_resp.json()["name"] == "Masala Dosa"


def test_update_and_delete_menu_item(client: TestClient) -> None:
    """PUT /menu/{id} updates item (200) and DELETE /menu/{id} removes it (204)."""
    client.post("/menu", json={"item_id": 10, "name": "Samosa", "price": "15.00", "available": True})

    update_resp = client.put(
        "/menu/10",
        json={"name": "Punjabi Samosa", "price": "20.00", "available": False},
    )
    assert update_resp.status_code == 200
    assert update_resp.json() == {
        "item_id": 10,
        "name": "Punjabi Samosa",
        "price": "20.00",
        "available": False,
    }

    delete_resp = client.delete("/menu/10")
    assert delete_resp.status_code == 204
    assert delete_resp.content == b""

    after_delete = client.get("/menu/10")
    assert after_delete.status_code == 404


def test_missing_menu_id_returns_404(client: TestClient) -> None:
    """GET, PUT, and DELETE on a non-existent item_id return 404."""
    assert client.get("/menu/999").status_code == 404
    assert client.put("/menu/999", json={"name": "Tea", "price": "10.00", "available": True}).status_code == 404
    assert client.delete("/menu/999").status_code == 404


def test_duplicate_menu_item_id_returns_409(client: TestClient) -> None:
    """Creating a menu item with an already existing item_id returns 409 Conflict."""
    payload = {"item_id": 5, "name": "Idli Plate", "price": "35.00", "available": True}
    assert client.post("/menu", json=payload).status_code == 201

    dup_resp = client.post("/menu", json={"item_id": 5, "name": "Vada", "price": "40.00", "available": True})
    assert dup_resp.status_code == 409
    assert "5" in dup_resp.json()["detail"]


@pytest.mark.parametrize("bad_price", [0, -25.50, "0.00", "-1.00", "19.999", "not-a-number"])
def test_invalid_menu_price_returns_422(client: TestClient, bad_price: object) -> None:
    """Zero, negative, >2 decimal, or non-numeric prices are rejected with 422."""
    resp = client.post(
        "/menu",
        json={"item_id": 11, "name": "Lemonade", "price": bad_price, "available": True},
    )
    assert resp.status_code == 422


@pytest.mark.parametrize("bad_name", ["", "   "])
def test_empty_menu_item_name_returns_422(client: TestClient, bad_name: str) -> None:
    """Empty or whitespace-only item names are rejected with 422."""
    resp = client.post(
        "/menu",
        json={"item_id": 12, "name": bad_name, "price": "25.00", "available": True},
    )
    assert resp.status_code == 422
