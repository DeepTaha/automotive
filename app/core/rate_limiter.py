from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi import Request
from fastapi.responses import JSONResponse
import redis

from app.core.config import settings

# Optional: Use Redis for distributed rate limiting
if getattr(settings, "REDIS_URL", None):
    storage_uri = settings.REDIS_URL
else:
    storage_uri = "memory://"

limiter = Limiter(
    key_func=get_remote_address,  #IP Address of each user
    storage_uri=storage_uri,
    default_limits=["200/minute"]  # Global default limit
)


# Custom exception handler - exceeds the limit of request 
async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={
            "detail": "Too many requests. Please try again later."
        },
    )