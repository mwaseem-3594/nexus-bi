
import pytest

from fastapi import HTTPException

from backend.app.core.dependencies import (
    get_current_membership,
    require_roles,
)
from backend.app.core.security import hash_password
from backend.app.models import (
    Organization,
    OrganizationMembership,
    User,
)


def create_user(db):
    """Create a test user."""

    user = User(
        email="organization-test@nexusbi.test",
        password_hash=hash_password(
            "NexusBI-Organization-Test-Password"
        ),
        is_active=True,
    )

    db.add(user)
    db.flush()

    return user


def create_organization(db, name="Test Organization"):
    """Create a test organization."""

    organization = Organization(name=name)

    db.add(organization)
    db.flush()

    return organization


def create_membership(db, user, organization, role):
    """Connect a user to an organization with a role."""

    membership = OrganizationMembership(
        user_id=user.user_id,
        organization_id=organization.organization_id,
        role=role,
    )

    db.add(membership)
    db.flush()

    return membership


# --------------------------------------------------
# ORGANIZATION MEMBERSHIP TESTS
# --------------------------------------------------

def test_user_without_membership_is_rejected(client):
    """A user without an organization must be rejected."""

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        user = create_user(db)
        db.commit()

        with pytest.raises(HTTPException) as error:
            get_current_membership(
                current_user=user,
                db=db,
            )

        assert error.value.status_code == 403
        assert error.value.detail == (
            "You do not belong to an organization."
        )


def test_user_with_one_membership_is_accepted(client):
    """A user with exactly one membership gets that membership."""

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        user = create_user(db)
        organization = create_organization(db)

        membership = create_membership(
            db,
            user,
            organization,
            "admin",
        )

        db.commit()

        result = get_current_membership(
            current_user=user,
            db=db,
        )

        assert result.membership_id == membership.membership_id
        assert result.organization_id == organization.organization_id
        assert result.role == "admin"


def test_user_with_multiple_memberships_is_rejected(client):
    """A user with multiple organizations needs organization selection."""

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        user = create_user(db)

        organization_one = create_organization(
            db,
            "Organization One",
        )

        organization_two = create_organization(
            db,
            "Organization Two",
        )

        create_membership(
            db,
            user,
            organization_one,
            "admin",
        )

        create_membership(
            db,
            user,
            organization_two,
            "analyst",
        )

        db.commit()

        with pytest.raises(HTTPException) as error:
            get_current_membership(
                current_user=user,
                db=db,
            )

        assert error.value.status_code == 403
        assert "Multiple organization memberships" in (
            error.value.detail
        )


# --------------------------------------------------
# ROLE AUTHORIZATION TESTS
# --------------------------------------------------

@pytest.mark.parametrize("role", ["admin", "analyst"])
def test_admin_and_analyst_can_upload(client, role):
    """Admin and Analyst roles can access upload operations."""

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        user = create_user(db)
        organization = create_organization(db)

        membership = create_membership(
            db,
            user,
            organization,
            role,
        )

        db.commit()

        upload_permission = require_roles(
            "admin",
            "analyst",
        )

        result = upload_permission(
            membership=membership,
        )

        assert result.role == role


def test_viewer_cannot_upload(client):
    """Viewer role must not be allowed to upload datasets."""

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        user = create_user(db)
        organization = create_organization(db)

        membership = create_membership(
            db,
            user,
            organization,
            "viewer",
        )

        db.commit()

        upload_permission = require_roles(
            "admin",
            "analyst",
        )

        with pytest.raises(HTTPException) as error:
            upload_permission(
                membership=membership,
            )

        assert error.value.status_code == 403
        assert error.value.detail == (
            "You do not have permission to perform this action."
        )


def test_viewer_can_view_datasets(client):
    """Viewer role is allowed to view datasets."""

    session_factory = client.app.state.test_session_local

    with session_factory() as db:
        user = create_user(db)
        organization = create_organization(db)

        membership = create_membership(
            db,
            user,
            organization,
            "viewer",
        )

        db.commit()

        view_permission = require_roles(
            "admin",
            "analyst",
            "viewer",
        )

        result = view_permission(
            membership=membership,
        )

        assert result.role == "viewer"


# --------------------------------------------------
# ROLE CONFIGURATION TESTS
# --------------------------------------------------

def test_invalid_role_configuration_is_rejected():
    """Unknown roles must not be accepted."""

    with pytest.raises(ValueError):
        require_roles("superadmin")


def test_empty_role_configuration_is_rejected():
    """At least one allowed role must be provided."""

    with pytest.raises(ValueError):
        require_roles()
