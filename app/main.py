from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware
from app.api.v1.api import router as api_router
from app.db.session import engine
from app.db.base import Base
from app.models import user, vehicle
from app.core.config import settings

app = FastAPI(title="Automotive Service API")

app.add_middleware(SessionMiddleware, secret_key=settings.SECRET_KEY)

@app.on_event("startup")
async def on_startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

app.include_router(api_router, prefix="/api/v1")