
import logging
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.security import hash_password
from backend.app.core.tokens import create_access_token
from backend.app.models import Organization, OrganizationMembership, User


def create_admin_headers(client):
    """Create a test admin user and return authenticated request headers."""

    SessionLocal = client.app.state.test_session_local
    db = SessionLocal()

    try:
        unique_id = str(uuid4())

        organization = Organization(
            name=f"Test Organization {unique_id}"
        )

        user = User(
            email=f"admin-{unique_id}@example.com",
            password_hash=hash_password("NexusBI-Test-Password-123"),
            is_active=True,
        )

        db.add(organization)
        db.add(user)
        db.flush()

        membership = OrganizationMembership(
            user_id=user.user_id,
            organization_id=organization.organization_id,
            role="admin",
        )

        db.add(membership)
        db.commit()

        access_token = create_access_token(
            subject=str(user.user_id)
        )

        return {
            "Authorization": f"Bearer {access_token}"
        }

    finally:
        db.close()


def test_dataset_not_found_returns_standard_error(client):
    """A missing dataset should return a consistent 404 response."""

    headers = create_admin_headers(client)

    response = client.get(
        "/api/v1/datasets/00000000-0000-0000-0000-000000000000",
        headers=headers,
    )

    assert response.status_code == 404

    assert response.json() == {
        "status": "error",
        "error": {
            "code": "HTTP_404",
            "message": "Dataset not found.",
        },
    }


def test_invalid_request_returns_standard_error(client):
    """A request missing required fields should return HTTP 422."""

    headers = create_admin_headers(client)

    response = client.post(
        "/api/v1/datasets/upload",
        json={},
        headers=headers,
    )

    assert response.status_code == 422

    assert response.json() == {
        "status": "error",
        "error": {
            "code": "REQUEST_VALIDATION_ERROR",
            "message": "The request contains invalid or missing fields.",
        },
    }


def test_unsupported_file_returns_standard_error(client):
    """An unsupported upload format should return HTTP 400."""

    headers = create_admin_headers(client)

    response = client.post(
        "/api/v1/datasets/upload",
        files={
            "file": (
                "sample.txt",
                "This is not a supported dataset.",
                "text/plain",
            )
        },
        headers=headers,
    )

    assert response.status_code == 400

    assert response.json() == {
        "status": "error",
        "error": {
            "code": "HTTP_400",
            "message": "Unsupported file type. Upload CSV or XLSX.",
        },
    }


def test_unexpected_error_returns_safe_response(client, caplog):
    """Unexpected errors return safe responses and detailed server logs."""

    caplog.set_level(
        logging.ERROR,
        logger="backend.app.core.exception_handlers",
    )

    def trigger_unexpected_error():
        raise RuntimeError("Sensitive internal database information")

    app.add_api_route(
        "/test-unexpected-error",
        trigger_unexpected_error,
        methods=["GET"],
    )

    try:
        with TestClient(
            app,
            raise_server_exceptions=False,
        ) as test_client:

            response = test_client.get(
                "/test-unexpected-error"
            )

    finally:
        app.router.routes[:] = [
            route
            for route in app.router.routes
            if getattr(route, "path", None) != "/test-unexpected-error"
        ]

    assert response.status_code == 500

    assert response.json() == {
        "status": "error",
        "error": {
            "code": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected server error occurred.",
        },
    }

    assert "Sensitive internal database information" not in response.text

    error_records = [
        record
        for record in caplog.records
        if record.name == "backend.app.core.exception_handlers"
        and record.message == "Unexpected API error occurred."
    ]

    assert len(error_records) == 1

    log_record = error_records[0]
    assert log_record.exc_info is not None
    assert isinstance(log_record.exc_info[1], RuntimeError)
    assert (
        "Sensitive internal database information"
        in str(log_record.exc_info[1])
    )
    assert log_record.exc_info[2] is not None
