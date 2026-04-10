from datetime import datetime, timedelta, timezone
from uuid import uuid4
import logging

from jose import JWTError, jwt
from fastapi import HTTPException, status
from passlib.context import CryptContext

from app.core.config import settings

# ---------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------
security_logger = logging.getLogger("app.security")

# ---------------------------------------------------------------------
# Password Hashing Configuration
# ---------------------------------------------------------------------
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plaintext password against a hashed password."""
    return pwd_context.verify(plain, hashed)


# ---------------------------------------------------------------------
# Helper Function to Generate Standard JWT Claims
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
# Token Creation Functions
# ---------------------------------------------------------------------
def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Create a JWT access token."""
    expires = expires_delta or timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    return _create_token(data, expires, token_type="access")


def create_refresh_token(data: dict) -> str:
    """Create a JWT refresh token."""
    expires = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    return _create_token(data, expires, token_type="refresh")


# ---------------------------------------------------------------------
# Token Decoding and Validation
# ---------------------------------------------------------------------
def decode_token(token: str, expected_type: str | None = None) -> dict:
    """
    Decode and validate a JWT token.
    
    Args:
        token: The JWT token.
        expected_type: Optional token type ("access" or "refresh").
    """
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
            audience="ai-service-cx-engine",
            issuer=settings.APP_NAME,
        )

        # Validate token type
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

        # Optional: Token revocation check (e.g., Redis)
        # if is_token_revoked(payload.get("jti")):
        #     raise HTTPException(
        #         status_code=status.HTTP_401_UNAUTHORIZED,
        #         detail="Token has been revoked",
        #     )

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