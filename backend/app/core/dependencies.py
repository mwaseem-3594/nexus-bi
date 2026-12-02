
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.tokens import (
    TokenValidationError,
    decode_access_token,
)
from backend.app.models import OrganizationMembership, User


# --------------------------------------------------
# 1. ACCESS TOKEN AUTHENTICATION
# --------------------------------------------------

# Read the access token from:
# Authorization: Bearer <access_token>
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
    db: Session = Depends(get_db),
) -> User:
    """
    Authenticate a request using its JWT access token.
    """

    # Check that the request includes a Bearer token.
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Verify the JWT.
    try:
        payload = decode_access_token(credentials.credentials)

    except TokenValidationError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error

    # Extract the user ID from the JWT subject.
    user_id = payload.get("sub")

    if not isinstance(user_id, str) or not user_id.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Retrieve the user from the database.
    user = (
        db.query(User)
        .filter(User.user_id == user_id)
        .first()
    )

    # Reject missing or inactive accounts.
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is unavailable.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


# --------------------------------------------------
# 2. ORGANIZATION MEMBERSHIP
# --------------------------------------------------

def get_current_membership(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrganizationMembership:
    """
    Retrieve the authenticated user's organization membership.

    Current development rule:
    A user must belong to exactly one organization.

    Multi-organization selection will be implemented later.
    """

    memberships = (
        db.query(OrganizationMembership)
        .filter(
            OrganizationMembership.user_id == current_user.user_id
        )
        .all()
    )

    # The user must belong to an organization.
    if not memberships:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not belong to an organization.",
        )

    # Do not silently select an organization.
    if len(memberships) > 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Multiple organization memberships found. "
                "Organization selection is required."
            ),
        )

    return memberships[0]


# --------------------------------------------------
# 3. ROLE-BASED AUTHORIZATION
# --------------------------------------------------

VALID_ROLES = {"admin", "analyst", "viewer"}


def require_roles(*allowed_roles: str):
    """
    Create a dependency that allows only specified organization roles.

    Example:
        Depends(require_roles("admin", "analyst"))
    """

    if not allowed_roles:
        raise ValueError("At least one allowed role is required.")

    invalid_roles = set(allowed_roles) - VALID_ROLES

    if invalid_roles:
        raise ValueError(
            f"Invalid roles: {', '.join(sorted(invalid_roles))}"
        )

    def role_checker(
        membership: OrganizationMembership = Depends(
            get_current_membership
        ),
    ) -> OrganizationMembership:

        if membership.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )

        return membership

    return role_checker
