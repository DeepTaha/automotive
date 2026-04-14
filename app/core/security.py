from datetime import datetime, timedelta, timezone
from uuid import uuid4
import logging

from jose import JWTError, jwt
from fastapi import HTTPException, status
from passlib.context import CryptContext

from app.core.config import settings

import redis.asyncio as aioredis
from app.core.config import settings

# ---------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------
security_logger = logging.getLogger("app.security")

# ---------------------------------------------------------------------
# Password Hashing
# ---------------------------------------------------------------------
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    return pwd_context.hash(password)

def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    return pwd_context.verify(plain, hashed)

# ---------------------------------------------------------------------
# Internal Token Builder
# NOTE: iat, jti, exp, nbf, iss, aud, type are all set HERE only.
# Callers must NOT set these in the payload they pass in — they will
# be ignored. Only pass business claims: sub, email, role, etc.
# ---------------------------------------------------------------------
def _create_token(data: dict, expires_delta: timedelta, token_type: str) -> str:
    now = datetime.now(timezone.utc)
    to_encode = data.copy()
    to_encode.update(
        {
            "exp": now + expires_delta,
            "iat": now,
            "nbf": now,
            "iss": settings.APP_NAME,
            "aud": "ai-service-cx-engine",
            "jti": str(uuid4()),
            "type": token_type,
        }
    )
    return jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )

# ---------------------------------------------------------------------
# Public Token Creation
# ---------------------------------------------------------------------
def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """
    Create a JWT access token.
    Only pass business claims in data (sub, email, role).
    Do NOT include iat, jti, exp — _create_token handles those.
    """
    expires = expires_delta or timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    return _create_token(data, expires, token_type="access")


def create_refresh_token(data: dict) -> str:
    """
    Create a JWT refresh token.
    Only pass business claims in data (sub, email, role).
    Do NOT include iat, jti, exp — _create_token handles those.
    """
    expires = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    return _create_token(data, expires, token_type="refresh")

# ---------------------------------------------------------------------
# Token Decoding and Validation
# ---------------------------------------------------------------------
async def decode_token(token: str, expected_type: str | None = None) -> dict:
    """
    Decode and validate a JWT token.

    Args:
        token: The JWT token string.
        expected_type: Pass "access" or "refresh" to enforce token type.

    Returns:
        The decoded payload as a dict.

    Raises:
        HTTPException 401 if token is invalid, expired, or wrong type.
    """
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
            audience="ai-service-cx-engine",
            issuer=settings.APP_NAME,
        )

        if expected_type and payload.get("type") != expected_type:
            security_logger.warning(
                "Invalid token type | expected=%s | received=%s | sub=%s",
                expected_type,
                payload.get("type"),
                payload.get("sub"),
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # -------------------------------------------------------------
        # Token revocation check (uncomment when Redis is wired up)
        # The jti stored here is the one actually inside the token —
        # safe to use for revocation lookups.
        # -------------------------------------------------------------
        if await is_token_revoked(payload.get("jti")):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has been revoked",
            )

        return payload

    except JWTError as exc:
        security_logger.warning(
            "Token decode failure | error=%s | token_prefix=%s",
            str(exc),
            token[:10],
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

        # ---------------------------------------------------------------------
# Redis Client for Token Revocation
# ---------------------------------------------------------------------
redis_client = aioredis.from_url(
    settings.REDIS_URL,
    encoding="utf-8",
    decode_responses=True,
)

# ---------------------------------------------------------------------
# Token Revocation
# ---------------------------------------------------------------------
async def revoke_token(jti: str, exp: int) -> None:
    """
    Revoke a token by storing its jti in Redis until it expires.
    The key auto-deletes when the token's natural expiry passes.
    """
    now = int(datetime.now(timezone.utc).timestamp())
    ttl = exp - now

    if ttl <= 0:
        # Token already expired — nothing to revoke
        security_logger.info("Revoke called on already-expired token | jti=%s", jti)
        return

    await redis_client.setex(
        name=f"revoked_jti:{jti}",
        time=ttl,
        value="revoked",
    )
    security_logger.info("Token revoked | jti=%s | ttl=%ss", jti, ttl)


async def is_token_revoked(jti: str) -> bool:
    """Check if a token has been revoked."""
    result = await redis_client.get(f"revoked_jti:{jti}")
    return result is not None