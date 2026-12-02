
import secrets

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Response
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse

from backend.app.core.config import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    AUTH_COOKIE_PATH,
    AUTH_COOKIE_SAMESITE,
    AUTH_COOKIE_SECURE,
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    REFRESH_TOKEN_EXPIRE_DAYS,
)
from backend.app.core.database import get_db
from backend.app.core.security import hash_password, verify_password
from backend.app.core.tokens import create_access_token
from backend.app.models import User
from backend.app.schemas.auth import LoginRequest, LoginResponse
from backend.app.services.auth.refresh_tokens import (
    InvalidRefreshTokenError,
    RefreshTokenReuseError,
    create_refresh_session,
    revoke_refresh_token,
    rotate_refresh_token,
)


router = APIRouter()


# --------------------------------------------------
# PASSWORD TIMING PROTECTION
# --------------------------------------------------

DUMMY_PASSWORD_HASH = hash_password(
    "Nexus-BI-Dummy-Password-For-Timing"
)


# --------------------------------------------------
# COOKIE HELPERS
# --------------------------------------------------

def set_auth_cookies(
    response: Response,
    refresh_token: str,
    csrf_token: str,
) -> None:
    """Set refresh and CSRF cookies."""

    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        path=AUTH_COOKIE_PATH,
        secure=AUTH_COOKIE_SECURE,
        httponly=True,
        samesite=AUTH_COOKIE_SAMESITE,
    )

    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        max_age=REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        path=AUTH_COOKIE_PATH,
        secure=AUTH_COOKIE_SECURE,
        httponly=False,
        samesite=AUTH_COOKIE_SAMESITE,
    )


def clear_auth_cookies(response: Response) -> None:
    """Delete authentication cookies using matching cookie attributes."""

    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path=AUTH_COOKIE_PATH,
        secure=AUTH_COOKIE_SECURE,
        httponly=True,
        samesite=AUTH_COOKIE_SAMESITE,
    )

    response.delete_cookie(
        key=CSRF_COOKIE_NAME,
        path=AUTH_COOKIE_PATH,
        secure=AUTH_COOKIE_SECURE,
        httponly=False,
        samesite=AUTH_COOKIE_SAMESITE,
    )


def validate_csrf(
    csrf_cookie: str | None,
    csrf_header: str | None,
) -> None:
    """Validate the double-submit CSRF cookie and request header."""

    if not csrf_cookie or not csrf_header:
        raise HTTPException(
            status_code=403,
            detail="CSRF validation failed.",
        )

    if not secrets.compare_digest(csrf_cookie, csrf_header):
        raise HTTPException(
            status_code=403,
            detail="CSRF validation failed.",
        )


def auth_error_response(
    status_code: int,
    code: str,
    message: str,
) -> JSONResponse:
    """Build a standard error response and clear authentication cookies."""

    response = JSONResponse(
        status_code=status_code,
        content={
            "status": "error",
            "error": {
                "code": code,
                "message": message,
            },
        },
    )

    clear_auth_cookies(response)

    return response


# --------------------------------------------------
# LOGIN
# --------------------------------------------------

@router.post(
    "/login",
    response_model=LoginResponse,
    summary="User login",
    description="Authenticate a user and issue access and refresh tokens.",
)
def login(
    credentials: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    """Authenticate an active user and create a refresh session."""

    user = (
        db.query(User)
        .filter(User.email == credentials.email)
        .first()
    )

    password_hash = (
        user.password_hash
        if user is not None
        else DUMMY_PASSWORD_HASH
    )

    password_valid = verify_password(
        credentials.password,
        password_hash,
    )

    if (
        user is None
        or not password_valid
        or not user.is_active
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
        )

    access_token = create_access_token(
        subject=user.user_id,
    )

    refresh_token = create_refresh_session(
        db=db,
        user_id=user.user_id,
    )

    csrf_token = secrets.token_urlsafe(32)

    set_auth_cookies(
        response=response,
        refresh_token=refresh_token,
        csrf_token=csrf_token,
    )

    return {
        "status": "success",
        "message": "Login successful.",
        "data": {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        },
    }


# --------------------------------------------------
# REFRESH ACCESS TOKEN
# --------------------------------------------------

@router.post(
    "/refresh",
    summary="Refresh access token",
    description="Rotate the refresh token and issue a new access token.",
)
def refresh(
    response: Response,
    db: Session = Depends(get_db),
    refresh_token: str | None = Cookie(
        default=None,
        alias=REFRESH_COOKIE_NAME,
    ),
    csrf_cookie: str | None = Cookie(
        default=None,
        alias=CSRF_COOKIE_NAME,
    ),
    csrf_header: str | None = Header(
        default=None,
        alias="X-CSRF-Token",
    ),
):
    """Rotate the refresh token and issue a new JWT."""

    validate_csrf(csrf_cookie, csrf_header)

    if not refresh_token:
        return auth_error_response(
            status_code=401,
            code="INVALID_REFRESH_TOKEN",
            message="Refresh token is missing or invalid.",
        )

    try:
        new_refresh_token, user_id = rotate_refresh_token(
            db=db,
            raw_token=refresh_token,
        )

    except RefreshTokenReuseError:
        return auth_error_response(
            status_code=401,
            code="REFRESH_TOKEN_REUSE",
            message="Refresh token reuse detected. Please log in again.",
        )

    except InvalidRefreshTokenError:
        return auth_error_response(
            status_code=401,
            code="INVALID_REFRESH_TOKEN",
            message="Refresh token is invalid or expired.",
        )

    user = (
        db.query(User)
        .filter(User.user_id == user_id)
        .first()
    )

    if user is None or not user.is_active:
        revoke_refresh_token(
            db=db,
            raw_token=new_refresh_token,
        )

        return auth_error_response(
            status_code=401,
            code="INVALID_SESSION",
            message="This account is inactive or unavailable.",
        )

    access_token = create_access_token(
        subject=user.user_id,
    )

    new_csrf_token = secrets.token_urlsafe(32)

    set_auth_cookies(
        response=response,
        refresh_token=new_refresh_token,
        csrf_token=new_csrf_token,
    )

    return {
        "status": "success",
        "message": "Access token refreshed successfully.",
        "data": {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        },
    }


# --------------------------------------------------
# LOGOUT
# --------------------------------------------------

@router.post(
    "/logout",
    summary="User logout",
    description="Revoke the refresh-token family and clear authentication cookies.",
)
def logout(
    db: Session = Depends(get_db),
    refresh_token: str | None = Cookie(
        default=None,
        alias=REFRESH_COOKIE_NAME,
    ),
    csrf_cookie: str | None = Cookie(
        default=None,
        alias=CSRF_COOKIE_NAME,
    ),
    csrf_header: str | None = Header(
        default=None,
        alias="X-CSRF-Token",
    ),
):
    """Revoke the current refresh-token family."""

    validate_csrf(csrf_cookie, csrf_header)

    if refresh_token:
        revoke_refresh_token(
            db=db,
            raw_token=refresh_token,
        )

    response = JSONResponse(
        status_code=200,
        content={
            "status": "success",
            "message": "Logout successful.",
            "data": {},
        },
    )

    clear_auth_cookies(response)

    return response
