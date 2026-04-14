from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException, status

from app.models.user import User
from app.schemas.auth import UserCreate, UserUpdate
from app.core.security import hash_password, verify_password

from app.models.user import User, UserRole  

from app.repository.user_repository import UserRepository

from app.core.exceptions import (
    NotFoundException,
    AlreadyExistsException,
    UnauthorizedException,
    ForbiddenException,
)


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    return await UserRepository(db).get_by_email(email)


async def get_user_by_username(db: AsyncSession, username: str) -> User | None:
    return await UserRepository(db).get_by_username(username)


async def get_user_by_id(db: AsyncSession, user_id: int) -> User | None:
    return await UserRepository(db).get_by_id(user_id)


async def create_user(db: AsyncSession, data: UserCreate) -> User:
    repo = UserRepository(db)

    if await repo.get_by_email(data.email.lower()):
        raise AlreadyExistsException("Email already registered")

    if data.username and await repo.get_by_username(data.username):
        raise AlreadyExistsException("Username already taken")

    user = User(
        email=data.email.lower(),
        username=data.username,
        hashed_password=hash_password(data.password),
        full_name=data.full_name,
        role=UserRole.AGENT,
    )
    return await repo.create(user)


async def authenticate_user(db: AsyncSession, email: str, password: str) -> User:
    repo = UserRepository(db)

    user = await repo.get_by_email(email.lower()) or await repo.get_by_username(email)

    if not user or not verify_password(password, user.hashed_password):
        raise UnauthorizedException("Incorrect email/username or password")
    if not user.is_active:
        raise ForbiddenException("User account is deactivated")
    return user


async def update_user(db: AsyncSession, user: User, data: UserUpdate) -> User:
    repo = UserRepository(db)

    if data.full_name is not None:
        user.full_name = data.full_name
    if data.password is not None:
        user.hashed_password = hash_password(data.password)

    return await repo.update(user)


async def deactivate_user(db: AsyncSession, user_id: int) -> User:
    repo = UserRepository(db)

    user = await repo.get_by_id(user_id)
    if not user:
        raise NotFoundException("User not found")

    return await repo.deactivate(user)