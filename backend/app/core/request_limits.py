import json

from backend.app.core.limits import MAX_FILE_SIZE


MAX_REQUEST_BODY_SIZE = MAX_FILE_SIZE + (1024 * 1024)
REQUEST_BODY_TOO_LARGE_MESSAGE = (
    "Request body exceeds the maximum allowed size of "
    f"{MAX_REQUEST_BODY_SIZE / (1024 * 1024):g} MiB."
)

PROTECTED_UPLOAD_PATHS = {
    "/api/v1/datasets/upload",
    "/api/v1/datasets/analyze",
}


class UploadRequestSizeLimitMiddleware:
    """
    Enforce request-body limits and validate HTTP request framing
    on dataset upload endpoints.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or scope.get("path") not in PROTECTED_UPLOAD_PATHS
        ):
            await self.app(scope, receive, send)
            return

        async def send_error(status_code, error_code, message):
            error_content = json.dumps(
                {
                    "status": "error",
                    "error": {
                        "code": error_code,
                        "message": message,
                    },
                }
            ).encode("utf-8")

            await send(
                {
                    "type": "http.response.start",
                    "status": status_code,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (
                            b"content-length",
                            str(len(error_content)).encode("ascii"),
                        ),
                    ],
                }
            )

            await send(
                {
                    "type": "http.response.body",
                    "body": error_content,
                }
            )

        headers = scope.get("headers", [])

        content_lengths = [
            value
            for name, value in headers
            if name.lower() == b"content-length"
        ]

        transfer_encodings = [
            value
            for name, value in headers
            if name.lower() == b"transfer-encoding"
        ]

        # Reject ambiguous or conflicting HTTP message framing.
        if len(content_lengths) > 1:
            await send_error(
                400,
                "HTTP_400",
                "Multiple Content-Length headers are not allowed.",
            )
            return

        if content_lengths and transfer_encodings:
            await send_error(
                400,
                "HTTP_400",
                "Content-Length and Transfer-Encoding cannot be used together.",
            )
            return

        declared_size = None

        if content_lengths:
            content_length = content_lengths[0]

            # Content-Length must contain only ASCII decimal digits.
            if not content_length or not content_length.isdigit():
                await send_error(
                    400,
                    "HTTP_400",
                    "Invalid Content-Length header.",
                )
                return

            normalized_length = content_length.lstrip(b"0") or b"0"

            if len(normalized_length) > len(str(MAX_REQUEST_BODY_SIZE)):
                declared_size = MAX_REQUEST_BODY_SIZE + 1
            else:
                declared_size = int(normalized_length)

            if declared_size > MAX_REQUEST_BODY_SIZE:
                await send_error(
                    413,
                    "HTTP_413",
                    REQUEST_BODY_TOO_LARGE_MESSAGE,
                )
                return

        request_size = 0
        request_too_large = False
        request_complete = False
        pending_response_messages = []

        async def limited_receive():
            nonlocal request_size, request_too_large, request_complete

            if request_too_large:
                return {"type": "http.disconnect"}

            message = await receive()

            if message["type"] == "http.request":
                request_size += len(message.get("body", b""))

                if request_size > MAX_REQUEST_BODY_SIZE:
                    request_too_large = True

                    # Do not forward the oversized chunk downstream.
                    return {
                        "type": "http.request",
                        "body": b"",
                        "more_body": False,
                    }

                if not message.get("more_body", False):
                    request_complete = True

            return message

        async def tracked_send(message):
            # Hold the response until the request size is verified.
            pending_response_messages.append(message)

        async def flush_response():
            for message in pending_response_messages:
                await send(message)

        async def drain_remaining_body():
            """Check unread request chunks after the endpoint returns."""

            while not request_complete and not request_too_large:
                message = await limited_receive()

                if message["type"] == "http.disconnect":
                    return

        try:
            await self.app(scope, limited_receive, tracked_send)

            if not request_complete and not request_too_large:
                await drain_remaining_body()

        except Exception:
            if request_too_large:
                await send_error(
                    413,
                    "HTTP_413",
                    REQUEST_BODY_TOO_LARGE_MESSAGE,
                )
                return

            # Discard any incomplete response. The outer
            # ServerErrorMiddleware must generate the 500 response.
            pending_response_messages.clear()
            raise

        if request_too_large:
            await send_error(
                413,
                "HTTP_413",
                REQUEST_BODY_TOO_LARGE_MESSAGE,
            )
            return

        await flush_response()
