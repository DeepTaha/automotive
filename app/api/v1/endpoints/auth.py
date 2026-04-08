from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.auth import Token, UserCreate, UserResponse, UserUpdate, RefreshRequest
from app.services.auth_service import authenticate_user, create_user, update_user
from app.core.security import create_access_token, create_refresh_token, decode_token
from app.api.v1.dependencies import get_current_user
from app.models.user import User

from authlib.integrations.starlette_client import OAuth
from starlette.requests import Request
from starlette.responses import RedirectResponse
from app.core.config import settings

from app.services.auth_service import authenticate_user, create_user, update_user, get_user_by_email

router = APIRouter(prefix="/auth", tags=["auth"])

oauth = OAuth()
oauth.register(
    name="auth0",
    client_id=settings.AUTH0_CLIENT_ID,
    client_secret=settings.AUTH0_CLIENT_SECRET,
    client_kwargs={"scope": "openid email profile"},
    server_metadata_url=f"https://{settings.AUTH0_DOMAIN}/.well-known/openid-configuration",
)

@router.post("/register", response_model=UserResponse, status_code=201)
async def register(data: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new user (admin, agent, or viewer)."""
    return await create_user(db, data)


@router.post("/login", response_model=Token)
async def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """Login with email + password, returns access and refresh tokens."""
    user = await authenticate_user(db, email=form.username, password=form.password)
    access_token = create_access_token({"sub": user.email})
    refresh_token = create_refresh_token({"sub": user.email})
    return Token(access_token=access_token, refresh_token=refresh_token)


@router.post("/refresh", response_model=Token)
async def refresh_token(body: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """Exchange a refresh token for a new access + refresh token pair."""
    payload = decode_token(body.refresh_token)
    if payload.get("type") != "refresh":
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid refresh token")
    email = payload.get("sub")
    access_token = create_access_token({"sub": email})
    new_refresh = create_refresh_token({"sub": email})
    return Token(access_token=access_token, refresh_token=new_refresh)


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """Get current authenticated user profile."""
    return current_user


@router.patch("/me", response_model=UserResponse)
async def update_me(
    data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update current user's profile or password."""
    return await update_user(db, current_user, data)


@router.get("/google")
async def google_login(request: Request):
    """Redirect user to Auth0 Google login."""
    return await oauth.auth0.authorize_redirect(request, settings.AUTH0_CALLBACK_URL)

@router.get("/callback")
async def auth_callback(request: Request, db: AsyncSession = Depends(get_db)):
    """Auth0 callback — creates or logs in user, returns tokens."""
    token = await oauth.auth0.authorize_access_token(request)
    userinfo = token.get("userinfo")

    if not userinfo:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=400, detail="Could not fetch user info from Auth0")

    email = userinfo["email"]
    full_name = userinfo.get("name")

    # Get existing user or create new one
    user = await get_user_by_email(db, email)
    if not user:
        from app.schemas.auth import UserCreate
        user = await create_user(db, UserCreate(
            email=email,
            full_name=full_name,
            password=token["access_token"],  # dummy password, won't be used
            role="agent"
        ))

    access_token = create_access_token({"sub": user.email})
    refresh_token = create_refresh_token({"sub": user.email})
    return Token(access_token=access_token, refresh_token=refresh_token)