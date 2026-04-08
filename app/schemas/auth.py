from pydantic import BaseModel, EmailStr
from datetime import datetime


class UserBase(BaseModel):
    email: EmailStr
    full_name: str | None = None
    username : str | None = None


class UserCreate(UserBase):
    password: str
    role: str = "agent"


class UserUpdate(BaseModel):
    full_name: str | None = None
    password: str | None = None
    role: str | None = None


class UserResponse(UserBase):
    id: int
    role: str
    username: str | None = None
    is_active: bool
    is_superuser: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    email: str | None = None


class RefreshRequest(BaseModel):
    refresh_token: str