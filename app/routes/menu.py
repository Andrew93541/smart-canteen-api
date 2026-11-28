"""HTTP route definitions for menu CRUD operations."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response, status

from app.models.menu import MenuItemCreate, MenuItemResponse, MenuItemUpdate
from app.services.menu_service import MenuService, get_menu_service

router = APIRouter(prefix="/menu", tags=["Menu"])


@router.get(
    "",
    response_model=list[MenuItemResponse],
    status_code=status.HTTP_200_OK,
    summary="List all menu items",
)
def list_menu_items(
    service: Annotated[MenuService, Depends(get_menu_service)],
) -> list[MenuItemResponse]:
    return service.list_items()


@router.post(
    "",
    response_model=MenuItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new menu item",
    responses={
        status.HTTP_409_CONFLICT: {"description": "Duplicate menu item_id"},
    },
)
def create_menu_item(
    payload: MenuItemCreate,
    service: Annotated[MenuService, Depends(get_menu_service)],
) -> MenuItemResponse:
    return service.create_item(payload)


@router.get(
    "/{item_id}",
    response_model=MenuItemResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a menu item by ID",
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Menu item not found"},
    },
)
def get_menu_item(
    item_id: Annotated[int, Path(ge=1, description="Unique menu item ID")],
    service: Annotated[MenuService, Depends(get_menu_service)],
) -> MenuItemResponse:
    return service.get_item(item_id)


@router.put(
    "/{item_id}",
    response_model=MenuItemResponse,
    status_code=status.HTTP_200_OK,
    summary="Update an existing menu item",
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Menu item not found"},
    },
)
def update_menu_item(
    item_id: Annotated[int, Path(ge=1, description="Unique menu item ID")],
    payload: MenuItemUpdate,
    service: Annotated[MenuService, Depends(get_menu_service)],
) -> MenuItemResponse:
    return service.update_item(item_id, payload)


@router.delete(
    "/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete a menu item",
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Menu item not found"},
    },
)
def delete_menu_item(
    item_id: Annotated[int, Path(ge=1, description="Unique menu item ID")],
    service: Annotated[MenuService, Depends(get_menu_service)],
) -> Response:
    service.delete_item(item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
