from getpass import getpass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.app.core.config import (
    DEFAULT_ORGANIZATION_ID,
    DEFAULT_ORGANIZATION_NAME,
)
from backend.app.core.database import SessionLocal
from backend.app.core.security import hash_password, validate_password
from backend.app.models import (
    Organization,
    OrganizationMembership,
    User,
)


def validate_email(email: str) -> str:
    """Perform basic email format validation."""

    email = email.strip().lower()

    if (
        not email
        or len(email) > 320
        or " " in email
        or email.count("@") != 1
    ):
        raise ValueError("Please enter a valid email address.")

    local_part, domain = email.split("@")

    if not local_part or not domain or "." not in domain:
        raise ValueError("Please enter a valid email address.")

    return email


def create_initial_admin() -> None:
    """Create the first administrator for the development organization."""

    print("\n====================================")
    print(" NEXUS BI - INITIAL ADMIN SETUP")
    print("====================================\n")

    email = validate_email(input("Administrator email: "))

    password = getpass("Administrator password: ")
    confirm_password = getpass("Confirm password: ")

    if password != confirm_password:
        raise ValueError("Passwords do not match.")

    validate_password(password)

    # Hash the password before opening the database transaction.
    password_hash = hash_password(password)

    with SessionLocal() as db:

        try:
            with db.begin():

                # Confirm that the configured organization exists.
                organization = db.scalar(
                    select(Organization).where(
                        Organization.organization_id
                        == DEFAULT_ORGANIZATION_ID
                    )
                )

                if organization is None:
                    raise RuntimeError(
                        "The configured development organization "
                        "does not exist. Check your database and migrations."
                    )

                if organization.name != DEFAULT_ORGANIZATION_NAME:
                    raise RuntimeError(
                        "The organization ID does not match the "
                        "configured development organization."
                    )

                # This command is only for initial administrator setup.
                existing_admin = db.scalar(
                    select(OrganizationMembership).where(
                        OrganizationMembership.organization_id
                        == DEFAULT_ORGANIZATION_ID,
                        OrganizationMembership.role == "admin",
                    )
                )

                if existing_admin is not None:
                    raise RuntimeError(
                        "An administrator already exists for this "
                        "organization. Initial setup is already complete."
                    )

                # Do not create duplicate user accounts.
                existing_user = db.scalar(
                    select(User).where(User.email == email)
                )

                if existing_user is not None:
                    raise ValueError(
                        "An account with this email already exists."
                    )

                # Create the administrator account.
                admin = User(
                    email=email,
                    password_hash=password_hash,
                    is_active=True,
                )

                db.add(admin)
                db.flush()

                # Assign administrator role in the organization.
                membership = OrganizationMembership(
                    user_id=admin.user_id,
                    organization_id=DEFAULT_ORGANIZATION_ID,
                    role="admin",
                )

                db.add(membership)

            print("\nAdministrator created successfully.")
            print(f"Email: {email}")
            print(f"Organization: {DEFAULT_ORGANIZATION_NAME}")
            print("Role: admin")
            print("Password stored as an Argon2id hash.")
            print("\nYou can now use this account for login.")

        except IntegrityError:
            print(
                "\nAdministrator creation failed because of a "
                "database constraint. No partial account was saved."
            )
            raise


if __name__ == "__main__":
    try:
        create_initial_admin()

    except (ValueError, RuntimeError) as error:
        print(f"\nSetup failed: {error}")

    except KeyboardInterrupt:
        print("\nSetup cancelled.")
