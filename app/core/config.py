# Add these fields to your existing app/core/config.py Settings class:

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "AI Service CX Engine"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False

    DATABASE_URL: str 
    REDIS_URL: str 

    # Auth
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    CORS_ORIGINS: List[str] = []

     # Auth0
    AUTH0_DOMAIN: str = ""
    AUTH0_CLIENT_ID: str = ""
    AUTH0_CLIENT_SECRET: str = ""
    AUTH0_CALLBACK_URL: str = "http://localhost:8000/api/v1/auth/callback"


settings = Settings()


# --- .env additions ---
# SECRET_KEY=your-super-secret-key-min-32-chars
# ACCESS_TOKEN_EXPIRE_MINUTES=30
# REFRESH_TOKEN_EXPIRE_DAYS=7