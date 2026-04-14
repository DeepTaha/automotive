from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.sessions import SessionMiddleware
from slowapi.middleware import SlowAPIMiddleware
from slowapi.errors import RateLimitExceeded

from app.api.v1.api import router as api_router
from app.db.session import engine
from app.db.base import Base
from app.models import user
from app.core.config import settings
from app.core.exceptions import AppException

# ✅ Import the rate limiter and its handler
from app.core.rate_limiter import limiter, rate_limit_exceeded_handler


app = FastAPI(title="Automotive Service API")


app.state.limiter = limiter

app.add_middleware(SlowAPIMiddleware)

# Existing session middleware (used for OAuth)
app.add_middleware(SessionMiddleware, secret_key=settings.SECRET_KEY)


@app.on_event("startup")
async def on_startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


# Existing custom exception handler
@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail}
    )


# ✅ Register rate limit exception handler
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)


# Include API routers
app.include_router(api_router, prefix="/api/v1")