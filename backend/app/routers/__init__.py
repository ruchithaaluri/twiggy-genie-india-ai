from app.routers.auth import auth_router, eval_router, profile_router
from app.routers.catalog import router as catalog_router
from app.routers.chat import router as chat_router
from app.routers.commerce import cart_router, orders_router
from app.routers.group_orders import router as group_orders_router

__all__ = [
    "auth_router",
    "eval_router",
    "profile_router",
    "catalog_router",
    "chat_router",
    "cart_router",
    "orders_router",
    "group_orders_router",
]
