import asyncio
import json
from uuid import uuid4

from backend.app.core import tokens
from backend.app.core.security import hash_password
from backend.app.models import (
    Organization,
    OrganizationMembership,
    User,
)

from backend.app.core.request_limits import (
    MAX_REQUEST_BODY_SIZE,
    UploadRequestSizeLimitMiddleware,
)


def run_asgi_request(
    path,
    headers=None,
    body_chunks=None,
    application=None,
):
    """Run the middleware using a small in-memory ASGI test application."""

    headers = headers or []
    body_chunks = body_chunks or []

    responses = []
    chunks = list(body_chunks)

    async def receive():
        if chunks:
            body = chunks.pop(0)

            return {
                "type": "http.request",
                "body": body,
                "more_body": bool(chunks),
            }

        return {
            "type": "http.disconnect",
        }

    async def send(message):
        responses.append(message)

    async def default_application(scope, receive, send):
        while True:
            message = await receive()

            if message["type"] == "http.disconnect":
                break

            if not message.get("more_body", False):
                break

        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [],
            }
        )

        await send(
            {
                "type": "http.response.body",
                "body": b'{"status":"ok"}',
            }
        )

    if application is None:
        application = default_application

    middleware = UploadRequestSizeLimitMiddleware(application)

    scope = {
        "type": "http",
        "method": "POST",
        "path": path,
        "headers": headers,
    }

    asyncio.run(middleware(scope, receive, send))

    return responses


def test_oversized_content_length_is_rejected_immediately():
    """Reject a declared oversized upload before reading its body."""

    responses = run_asgi_request(
        "/api/v1/datasets/upload",
        headers=[
            (
                b"content-length",
                str(MAX_REQUEST_BODY_SIZE + 1).encode("ascii"),
            )
        ],
    )

    assert responses[0]["status"] == 413

    payload = json.loads(responses[1]["body"])

    assert payload["status"] == "error"
    assert payload["error"]["code"] == "HTTP_413"


def test_streaming_body_limit_works_without_content_length():
    """Reject oversized streamed bodies even without Content-Length."""

    responses = run_asgi_request(
        "/api/v1/datasets/analyze",
        body_chunks=[
            b"x" * MAX_REQUEST_BODY_SIZE,
            b"x",
        ],
    )

    assert responses[0]["status"] == 413

    payload = json.loads(responses[1]["body"])

    assert payload["status"] == "error"
    assert payload["error"]["code"] == "HTTP_413"


def test_other_routes_are_not_affected():
    """The request limit must not restrict unrelated API endpoints."""

    responses = run_asgi_request(
        "/api/v1/auth/login",
        headers=[
            (
                b"content-length",
                str(MAX_REQUEST_BODY_SIZE + 1).encode("ascii"),
            )
        ],
    )

    assert responses[0]["status"] == 200


def test_fastapi_application_returns_413_for_oversized_content_length(
    client,
):
    """Verify 413 behavior through the real FastAPI middleware stack."""

    response = client.post(
        "/api/v1/datasets/upload",
        content=b"x",
        headers={
            "content-length": str(MAX_REQUEST_BODY_SIZE + 1),
        },
    )

    assert response.status_code == 413
    assert response.json() == {
        "status": "error",
        "error": {
            "code": "HTTP_413",
            "message": (
                "Request body exceeds the maximum allowed size of 26 MiB."
            ),
        },
    }

def test_fastapi_application_returns_413_for_streamed_oversized_body(
    client,
):
    """Verify streaming size enforcement through the real FastAPI stack."""

    session_factory = client.app.state.test_session_local
    user_id = str(uuid4())
    organization_id = str(uuid4())

    with session_factory() as db:
        organization = Organization(
            organization_id=organization_id,
            name=f"Test Organization {organization_id}",
        )

        user = User(
            user_id=user_id,
            email=f"{user_id}@nexusbi.test",
            password_hash=hash_password("NexusBI-Test-Password-123"),
            is_active=True,
        )

        db.add_all([organization, user])
        db.flush()

        db.add(
            OrganizationMembership(
                user_id=user_id,
                organization_id=organization_id,
                role="admin",
            )
        )
        db.commit()

    access_token = tokens.create_access_token(subject=user_id)

    boundary = "nexusbi-streaming-test-boundary"

    multipart_prefix = (
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="file"; filename="large.csv"\r\n'
        "Content-Type: text/csv\r\n"
        "\r\n"
    ).encode("ascii")

    # First chunk reaches the exact request limit.
    first_chunk = (
        multipart_prefix
        + b"x" * (MAX_REQUEST_BODY_SIZE - len(multipart_prefix))
    )

    # The next byte exceeds the configured request limit.
    chunks = iter([
        first_chunk,
        b"x",
    ])

    response = client.post(
        "/api/v1/datasets/upload",
        content=chunks,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Transfer-Encoding": "chunked",
        },
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "HTTP_413"


def test_early_response_is_replaced_with_413_for_oversized_body():
    """An early response must not prevent a valid 413 response."""

    async def early_response_application(scope, receive, send):
        # Simulate an endpoint that starts responding before reading
        # the complete request body.
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [],
            }
        )

        await send(
            {
                "type": "http.response.body",
                "body": b"early response",
                "more_body": True,
            }
        )

        while True:
            message = await receive()

            if message["type"] == "http.disconnect":
                break

            if not message.get("more_body", False):
                break

        await send(
            {
                "type": "http.response.body",
                "body": b"response complete",
            }
        )

    responses = run_asgi_request(
        "/api/v1/datasets/upload",
        body_chunks=[
            b"x" * MAX_REQUEST_BODY_SIZE,
            b"x",
        ],
        application=early_response_application,
    )

    assert responses[0]["type"] == "http.response.start"
    assert responses[0]["status"] == 413
    assert sum(
        message["type"] == "http.response.start"
        for message in responses
    ) == 1

    payload = json.loads(responses[1]["body"])

    assert payload["status"] == "error"
    assert payload["error"]["code"] == "HTTP_413"

def assert_invalid_request_framing(headers, expected_message):
    """Assert malformed request framing is rejected before body reading."""

    responses = run_asgi_request(
        "/api/v1/datasets/upload",
        headers=headers,
    )

    assert responses[0]["type"] == "http.response.start"
    assert responses[0]["status"] == 400

    payload = json.loads(responses[1]["body"])

    assert payload == {
        "status": "error",
        "error": {
            "code": "HTTP_400",
            "message": expected_message,
        },
    }


def test_malformed_content_length_is_rejected():
    assert_invalid_request_framing(
        [(b"content-length", b"invalid")],
        "Invalid Content-Length header.",
    )


def test_negative_content_length_is_rejected():
    assert_invalid_request_framing(
        [(b"content-length", b"-1")],
        "Invalid Content-Length header.",
    )


def test_duplicate_content_length_headers_are_rejected():
    assert_invalid_request_framing(
        [
            (b"content-length", b"10"),
            (b"content-length", b"10"),
        ],
        "Multiple Content-Length headers are not allowed.",
    )


def test_conflicting_content_length_and_transfer_encoding_are_rejected():
    assert_invalid_request_framing(
        [
            (b"content-length", b"10"),
            (b"transfer-encoding", b"chunked"),
        ],
        "Content-Length and Transfer-Encoding cannot be used together.",
    )


def test_transfer_encoding_without_content_length_is_allowed():
    responses = run_asgi_request(
        "/api/v1/datasets/upload",
        headers=[(b"transfer-encoding", b"chunked")],
        body_chunks=[b"small upload"],
    )

    assert responses[0]["type"] == "http.response.start"
    assert responses[0]["status"] == 200


def test_unhandled_exception_discards_buffered_response():
    """An unhandled exception must not leak a buffered response."""

    responses = []

    async def failing_application(scope, receive, send):
        # Simulate an endpoint that starts a response and then fails.
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [],
            }
        )

        await send(
            {
                "type": "http.response.body",
                "body": b"partial response",
                "more_body": True,
            }
        )

        raise RuntimeError("Simulated endpoint failure")

    middleware = UploadRequestSizeLimitMiddleware(failing_application)

    async def receive():
        return {
            "type": "http.request",
            "body": b"small upload",
            "more_body": False,
        }

    async def send(message):
        responses.append(message)

    async def outer_server_error_handler(scope, receive, send):
        """Simulate Starlette ServerErrorMiddleware."""

        try:
            await middleware(scope, receive, send)

        except Exception:
            await send(
                {
                    "type": "http.response.start",
                    "status": 500,
                    "headers": [],
                }
            )

            await send(
                {
                    "type": "http.response.body",
                    "body": b"Internal Server Error",
                }
            )

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/datasets/upload",
        "headers": [],
    }

    asyncio.run(
        outer_server_error_handler(scope, receive, send)
    )

    response_starts = [
        message
        for message in responses
        if message["type"] == "http.response.start"
    ]

    assert len(response_starts) == 1
    assert response_starts[0]["status"] == 500

    response_bodies = [
        message["body"]
        for message in responses
        if message["type"] == "http.response.body"
    ]

    assert response_bodies == [b"Internal Server Error"]
