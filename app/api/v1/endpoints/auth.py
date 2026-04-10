import logging
import secrets
from uuid import uuid4
from datetime import datetime, timezone

from slowapi.util import get_remote_address
from fastapi import Request
from app.core.rate_limiter import limiter


from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
    Request,
)
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from authlib.integrations.starlette_client import OAuth

from app.db.session import get_db
from app.schemas.auth import (
    Token,
    UserCreate,
    UserResponse,
    UserUpdate,
    RefreshRequest,
    UserRoleUpdate,
)
from app.services.auth_service import (
    authenticate_user,
    create_user,
    update_user,
    get_user_by_email,
    get_user_by_id,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
)
from app.api.v1.dependencies import (
    get_current_user,
    require_roles,
)
from app.models.user import User, UserRole
from app.core.config import settings

# ---------------------------------------------------------------------
# Logging Configuration
# ---------------------------------------------------------------------
logger = logging.getLogger("app")
security_logger = logging.getLogger("app.security")

router = APIRouter(prefix="/auth", tags=["auth"])

# ---------------------------------------------------------------------
# OAuth (Auth0) Configuration
# ---------------------------------------------------------------------
oauth = OAuth()
oauth.register(
    name="auth0",
    client_id=settings.AUTH0_CLIENT_ID,
    client_secret=settings.AUTH0_CLIENT_SECRET,
    client_kwargs={"scope": "openid email profile"},
    server_metadata_url=f"https://{settings.AUTH0_DOMAIN}/.well-known/openid-configuration",
)

# ---------------------------------------------------------------------
# Helper Function to Generate Tokens
# ---------------------------------------------------------------------
def generate_tokens(email: str) -> Token:
    """Generate access and refresh tokens with standard claims."""
    now = datetime.now(timezone.utc)

    access_payload = {
        "sub": email,
        "type": "access",
        "iss": settings.APP_NAME,
        "aud": "ai-service-cx-engine",
        "iat": now,
        "jti": str(uuid4()),
    }

    refresh_payload = {
        "sub": email,
        "type": "refresh",
        "iss": settings.APP_NAME,
        "aud": "ai-service-cx-engine",
        "iat": now,
        "jti": str(uuid4()),
    }

    access_token = create_access_token(access_payload)
    refresh_token = create_refresh_token(refresh_payload)

    return Token(
        access_token=access_token,
        refresh_token=refresh_token,
    )

# ---------------------------------------------------------------------
# Register Endpoint (Public)
# ---------------------------------------------------------------------
@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("3/minute") 
async def register(
    request: Request,
    data: UserCreate,
    db: AsyncSession = Depends(get_db),
):
    """
    Register a new user.
    Role is automatically set to AGENT to prevent role injection.
    """
    email = data.email.lower()

    existing_user = await get_user_by_email(db, email)
    if existing_user:
        security_logger.warning(
            "Registration attempt with existing email | email=%s", email
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User with this email already exists",
        )

    user = await create_user(db, data)
    logger.info(
        "User registered successfully | user_id=%s | email=%s | role=%s",
        user.id,
        user.email,
        user.role,
    )
    return user

# ---------------------------------------------------------------------
# Login Endpoint
# ---------------------------------------------------------------------
@router.post("/login", response_model=Token)
@limiter.limit("5/minute") 

async def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """
    Authenticate user and return access and refresh tokens.
    """
    identifier = form.username.lower()
    logger.info("Login attempt | identifier=%s", identifier)

    try:
        user = await authenticate_user(
            db, email=identifier, password=form.password
        )
    except HTTPException:
        security_logger.warning(
            "Failed authentication | identifier=%s", identifier
        )
        raise

    tokens = generate_tokens(user.email)

    logger.info(
        "Login successful | user_id=%s | email=%s | role=%s",
        user.id,
        user.email,
        user.role,
    )
    return tokens

# ---------------------------------------------------------------------
# Refresh Token Endpoint
# ---------------------------------------------------------------------
@router.post("/refresh", response_model=Token)
@limiter.limit("10/minute")
async def refresh_token(
    request: Request,
    body: RefreshRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Exchange a refresh token for a new access and refresh token pair.
    """
    payload = decode_token(body.refresh_token, expected_type="refresh")
    email = payload.get("sub")

    if not email:
        security_logger.warning("Invalid refresh token payload")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )

    user = await get_user_by_email(db, email.lower())
    if not user or not user.is_active:
        security_logger.warning(
            "Refresh attempt for inactive or non-existent user | email=%s",
            email,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
        )

    logger.info(
        "Token refreshed | user_id=%s | email=%s",
        user.id,
        user.email,
    )
    return generate_tokens(user.email)

# ---------------------------------------------------------------------
# Get Current User Profile
# ---------------------------------------------------------------------
@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: User = Depends(get_current_user),
):
    """Retrieve the profile of the currently authenticated user."""
    logger.info(
        "Profile accessed | user_id=%s | email=%s",
        current_user.id,
        current_user.email,
    )
    return current_user

# ---------------------------------------------------------------------
# Update Current User Profile
# ---------------------------------------------------------------------
@router.patch("/me", response_model=UserResponse)
async def update_me(
    data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update the current user's profile information."""
    updated_user = await update_user(db, current_user, data)
    logger.info(
        "User profile updated | user_id=%s | email=%s",
        updated_user.id,
        updated_user.email,
    )
    return updated_user

# ---------------------------------------------------------------------
# Admin-Only: Update User Role
# ---------------------------------------------------------------------
@router.patch(
    "/users/{user_id}/role",
    response_model=UserResponse,
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)
async def update_user_role(
    user_id: int,
    data: UserRoleUpdate,
    db: AsyncSession = Depends(get_db),
):
    """
    Update a user's role.
    Accessible only to ADMIN users.
    """
    user = await get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    old_role = user.role
    user.role = data.role
    await db.commit()
    await db.refresh(user)

    security_logger.info(
        "User role updated | user_id=%s | old_role=%s | new_role=%s",
        user.id,
        old_role,
        user.role,
    )
    return user

# ---------------------------------------------------------------------
# OAuth Login Redirect (Auth0)
# ---------------------------------------------------------------------
@router.get("/google")
@limiter.limit("10/minute")
async def google_login(request: Request):
    """Redirect user to Auth0 Google login."""
    logger.info("Initiating Auth0 Google login")
    return await oauth.auth0.authorize_redirect(
        request, settings.AUTH0_CALLBACK_URL
    )

# ---------------------------------------------------------------------
# OAuth Callback Endpoint
# ---------------------------------------------------------------------
@router.get("/callback")
async def auth_callback(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Auth0 callback endpoint.
    Creates or logs in the user and returns JWT tokens.
    """
    try:
        token = await oauth.auth0.authorize_access_token(request)
        userinfo = token.get("userinfo")
    except Exception as exc:
        security_logger.error(
            "Auth0 authentication failed | error=%s", str(exc)
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Authentication with identity provider failed",
        )

    if not userinfo:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not fetch user info from Auth0",
        )

    if not userinfo.get("email_verified", False):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email not verified by identity provider",
        )

    email = userinfo["email"].lower()
    full_name = userinfo.get("name")

    user = await get_user_by_email(db, email)

    if not user:
        # Create a secure random password for OAuth users
        dummy_password = secrets.token_urlsafe(32)
        user = await create_user(
            db,
            UserCreate(
                email=email,
                full_name=full_name,
                username=None,
                password=dummy_password,
            ),
        )
        logger.info(
            "New OAuth user created | user_id=%s | email=%s",
            user.id,
            user.email,
        )
    else:
        logger.info(
            "Existing OAuth user logged in | user_id=%s | email=%s",
            user.id,
            user.email,
        )

    return generate_tokens(user.email)