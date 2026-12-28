import logging

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse


logger = logging.getLogger(__name__)


def create_error_response(
    status_code: int,
    error_code: str,
    message: str,
) -> JSONResponse:
    """Create a consistent Nexus BI API error response."""

    return JSONResponse(
        status_code=status_code,
        content={
            "status": "error",
            "error": {
                "code": error_code,
                "message": message,
            },
        },
    )


async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException,
):
    """Handle HTTP errors such as 400, 404 and 413."""

    detail = exc.detail

    if isinstance(detail, str):
        message = detail
    else:
        message = "The request could not be completed."

    return JSONResponse(
        status_code=exc.status_code,
        headers=exc.headers,
        content={
            "status": "error",
            "error": {
                "code": f"HTTP_{exc.status_code}",
                "message": message,
            },
        },
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
):
    """Handle invalid request data."""

    return create_error_response(
        status_code=422,
        error_code="REQUEST_VALIDATION_ERROR",
        message="The request contains invalid or missing fields.",
    )


async def unexpected_exception_handler(
    request: Request,
    exc: Exception,
):
    """Handle unexpected server errors safely."""

    logger.error(
        "Unexpected API error occurred.",
        exc_info=(type(exc), exc, exc.__traceback__),
    )

    return create_error_response(
        status_code=500,
        error_code="INTERNAL_SERVER_ERROR",
        message="An unexpected server error occurred.",
    )
