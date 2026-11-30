def test_dataset_not_found_returns_standard_error(client):
    """A missing dataset should return a consistent 404 response."""

    response = client.get(
        "/api/v1/datasets/00000000-0000-0000-0000-000000000000"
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

    response = client.post(
        "/api/v1/datasets/upload",
        json={},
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

    response = client.post(
        "/api/v1/datasets/upload",
        files={
            "file": (
                "sample.txt",
                "This is not a supported dataset.",
                "text/plain",
            )
        },
    )

    assert response.status_code == 400

    assert response.json() == {
        "status": "error",
        "error": {
            "code": "HTTP_400",
            "message": "Unsupported file type. Upload CSV or XLSX.",
        },
    }


def test_unexpected_error_returns_safe_response(client):
    """Unexpected errors should return HTTP 500 without leaking details."""

    from fastapi.testclient import TestClient
    from backend.app.main import app

    def trigger_unexpected_error():
        raise RuntimeError("Sensitive internal database information")

    app.add_api_route(
        "/test-unexpected-error",
        trigger_unexpected_error,
        methods=["GET"],
    )

    try:
        # Disable exception re-raising so we can inspect the HTTP 500 response.
        with TestClient(app, raise_server_exceptions=False) as test_client:
            response = test_client.get("/test-unexpected-error")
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
