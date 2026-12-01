
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.core.config import ACCESS_TOKEN_EXPIRE_MINUTES
from backend.app.core.database import get_db
from backend.app.core.security import hash_password, verify_password
from backend.app.core.tokens import create_access_token
from backend.app.models import User
from backend.app.schemas.auth import LoginRequest, LoginResponse


router = APIRouter()


# Generate one dummy hash at startup.
# This helps keep unknown-email and wrong-password
# authentication attempts closer in processing time.
DUMMY_PASSWORD_HASH = hash_password(
    "Nexus-BI-Dummy-Password-For-Timing"
)


@router.post(
    "/login",
    response_model=LoginResponse,
    summary="User login",
    description="Authenticate a user and issue a JWT access token.",
)
def login(
    credentials: LoginRequest,
    db: Session = Depends(get_db),
):
    """Authenticate an active user using email and password."""

    # 1. Find the user by normalized email.
    user = (
        db.query(User)
        .filter(User.email == credentials.email)
        .first()
    )

    # 2. Verify the password.
    # If the email does not exist, verify against a dummy hash.
    password_hash = (
        user.password_hash
        if user is not None
        else DUMMY_PASSWORD_HASH
    )

    password_valid = verify_password(
        credentials.password,
        password_hash,
    )

    # 3. Reject unknown users, incorrect passwords,
    # and inactive accounts with the same response.
    if (
        user is None
        or not password_valid
        or not user.is_active
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
        )

    # 4. Generate a short-lived JWT access token.
    access_token = create_access_token(
        subject=user.user_id,
    )

    # 5. Return the standard Nexus BI success response.
    return {
        "status": "success",
        "message": "Login successful.",
        "data": {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        },
    }
