"""Business logic service for canteen menu CRUD operations."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends

from app.models.menu import MenuItemCreate, MenuItemResponse, MenuItemUpdate
from app.services.exceptions import ResourceConflictError, ResourceNotFoundError
from app.storage.json_store import JsonStore, get_json_store


class MenuService:
    """Encapsulates menu CRUD operations backed by JsonStore."""

    def __init__(self, store: JsonStore) -> None:
        self._store = store

    def list_items(self) -> list[MenuItemResponse]:
        """Return all persisted menu items sorted by item_id."""
        records = self._store.read_menu()
        items = [MenuItemResponse.model_validate(record) for record in records]
        return sorted(items, key=lambda item: item.item_id)

    def get_item(self, item_id: int) -> MenuItemResponse:
        """Retrieve a single menu item by ID or raise ResourceNotFoundError."""
        for record in self._store.read_menu():
            if record.get("item_id") == item_id:
                return MenuItemResponse.model_validate(record)
        raise ResourceNotFoundError(f"Menu item with ID {item_id} was not found.")

    def create_item(self, payload: MenuItemCreate) -> MenuItemResponse:
        """Create and persist a new menu item, rejecting duplicate item_id values."""
        with self._store.lock:
            records = self._store.read_menu()
            if any(record.get("item_id") == payload.item_id for record in records):
                raise ResourceConflictError(
                    f"Menu item with ID {payload.item_id} already exists."
                )
            created = MenuItemResponse(
                item_id=payload.item_id,
                name=payload.name,
                price=payload.price,
                available=payload.available,
            )
            records.append(created.model_dump(mode="json"))
            self._store.write_menu(records)
            return created

    def update_item(self, item_id: int, payload: MenuItemUpdate) -> MenuItemResponse:
        """Update an existing menu item in place or raise ResourceNotFoundError."""
        with self._store.lock:
            records = self._store.read_menu()
            for index, record in enumerate(records):
                if record.get("item_id") == item_id:
                    updated = MenuItemResponse(
                        item_id=item_id,
                        name=payload.name,
                        price=payload.price,
                        available=payload.available,
                    )
                    records[index] = updated.model_dump(mode="json")
                    self._store.write_menu(records)
                    return updated
        raise ResourceNotFoundError(f"Menu item with ID {item_id} was not found.")

    def delete_item(self, item_id: int) -> None:
        """Delete an existing menu item by ID or raise ResourceNotFoundError."""
        with self._store.lock:
            records = self._store.read_menu()
            remaining = [record for record in records if record.get("item_id") != item_id]
            if len(remaining) == len(records):
                raise ResourceNotFoundError(f"Menu item with ID {item_id} was not found.")
            self._store.write_menu(remaining)


def get_menu_service(
    store: Annotated[JsonStore, Depends(get_json_store)],
) -> MenuService:
    """FastAPI dependency provider for MenuService."""
    return MenuService(store)
