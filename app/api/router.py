from fastapi import APIRouter
from sqlalchemy import text

from app.api.v1.auth import router as auth_router
from app.database.connection import engine

api_router = APIRouter()
api_router.include_router(auth_router, prefix="/api/v1")


@api_router.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}
