from fastapi import APIRouter

from app.modules.users.auth_api import router as auth_router
from app.modules.commerce.address_regions_api import router as address_regions_router
from app.modules.commerce.cart_api import router as cart_router
from app.modules.chat.api import router as chat_router
from app.modules.ops.debug_api import router as debug_router
from app.modules.ops.health_api import router as health_router
from app.modules.commerce.orders_api import router as orders_router
from app.modules.catalog.api import router as products_router
from app.modules.search.api import router as rag_router
from app.modules.users.api import router as users_router

api_router = APIRouter()
api_router.include_router(address_regions_router, tags=["address-regions"])
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(cart_router, prefix="/cart", tags=["cart"])
api_router.include_router(chat_router, prefix="/chat", tags=["chat"])
api_router.include_router(debug_router, prefix="/debug", tags=["debug"])
api_router.include_router(health_router, tags=["health"])
api_router.include_router(orders_router, tags=["orders"])
api_router.include_router(products_router, prefix="/products", tags=["products"])
api_router.include_router(rag_router, prefix="/rag", tags=["rag"])
api_router.include_router(users_router, prefix="/users", tags=["users"])
