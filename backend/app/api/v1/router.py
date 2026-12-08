from fastapi import APIRouter

from app.modules.askai.endpoints import chats, documents
from app.modules.health import health

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(chats.router, prefix="/askai")
api_v1_router.include_router(documents.router, prefix="/askai")
