from fastapi import Depends, Security
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.core.security import decode_token
from app.services.auth_service import get_user_by_email
from app.models.user import User, UserRole
from app.core.exceptions import (
    UnauthorizedException,
    ForbiddenException,
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(
    token: str = Security(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Retrieve the current authenticated user from the JWT."""
    payload = await decode_token(token, expected_type="access")
    email: str | None = payload.get("sub")

    if not email:
        raise UnauthorizedException("Could not validate credentials")

    user = await get_user_by_email(db, email.lower())

    if not user or not user.is_active:
        raise UnauthorizedException("Could not validate credentials")

    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Ensure the user account is active."""
    if not current_user.is_active:
        raise ForbiddenException("Inactive user")
    return current_user


async def get_current_superuser(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """Ensure the user has superuser privileges."""
    if current_user.role != UserRole.ADMIN and not current_user.is_superuser:
        raise ForbiddenException("Admin privileges required")
    return current_user


def require_roles(*allowed_roles: UserRole):
    """
    Dependency factory for role-based access control.
    Usage: Depends(require_roles(UserRole.ADMIN, UserRole.AGENT))
    """
    async def role_checker(
        current_user: User = Depends(get_current_active_user),
    ) -> User:
        if current_user.role not in allowed_roles:
            raise ForbiddenException("You do not have permission to perform this action")
        return current_user

    return role_checker