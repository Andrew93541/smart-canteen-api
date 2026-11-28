"""API router exports."""

from app.routes.bills import router as bills_router
from app.routes.menu import router as menu_router
from app.routes.orders import router as orders_router

__all__ = ["bills_router", "menu_router", "orders_router"]
