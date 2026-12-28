from contextlib import asynccontextmanager

from fastapi import FastAPI

from fastapi.responses import JSONResponse
from backend.app.api.routes.reports import router as reports_router
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError

# API routers
from backend.app.api.routes.uploads import router as uploads_router
from backend.app.api.routes.analysis import router as analysis_router
from backend.app.api.routes.auth import router as auth_router
from backend.app.api.routes.ask_nexus import router as ask_nexus_router

# Centralized exception handlers
from backend.app.core.exception_handlers import (
    http_exception_handler,
    validation_exception_handler,
    unexpected_exception_handler,
)

from backend.app.core.config import (
    CORS_ORIGINS,
    ENVIRONMENT,
    validate_application_configuration,
)

from backend.app.core.database import (
    close_database_connections,
    verify_database_connection,
)

from backend.app.core.request_limits import UploadRequestSizeLimitMiddleware
from backend.app.core.config import LOG_LEVEL
from backend.app.core.logging_config import configure_logging

# --------------------------------------------------
# APPLICATION LIFESPAN
# --------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Validate configuration and database connectivity
    before starting the application.
    """

    try:
        # Initialize application logging.
        configure_logging(LOG_LEVEL)

        # Validate application configuration.
        validate_application_configuration()

        # Check database connectivity in production only.
        if ENVIRONMENT == "production":
            verify_database_connection()

        yield

    finally:
        # Release database resources during shutdown.
        close_database_connections()


# --------------------------------------------------
# CREATE FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="Nexus BI API",
    description="Business Intelligence and Decision Intelligence Platform",
    version="0.1.0",
    lifespan=lifespan,
)


# --------------------------------------------------
# REGISTER CENTRALIZED EXCEPTION HANDLERS
# --------------------------------------------------

app.add_exception_handler(
    StarletteHTTPException,
    http_exception_handler,
)

app.add_exception_handler(
    RequestValidationError,
    validation_exception_handler,
)

app.add_exception_handler(
    Exception,
    unexpected_exception_handler,
)


# --------------------------------------------------
# ROOT ENDPOINT
# --------------------------------------------------

@app.get("/")
def root():
    return {
        "message": "Welcome to Nexus BI API",
        "status": "running",
        "version": "0.1.0",
    }


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "Nexus BI Backend",
    }


# --------------------------------------------------
# READINESS CHECK
# --------------------------------------------------

@app.get("/ready")
def readiness_check():
    """Verify that the application can reach its database."""

    try:
        verify_database_connection()
    except RuntimeError:
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "service": "Nexus BI Backend",
            },
        )

    return {
        "status": "ready",
        "service": "Nexus BI Backend",
    }


# --------------------------------------------------
# ANALYSIS ROUTES
# Register before dynamic dataset routes.
# --------------------------------------------------

app.include_router(
    analysis_router,
    prefix="/api/v1/datasets",
    tags=["Analysis"],
)
app.include_router(
    reports_router,
    prefix="/api/v1/reports",
    tags=["Reports"],
)

# --------------------------------------------------
# DATASET ROUTES
# --------------------------------------------------

app.include_router(
    uploads_router,
    prefix="/api/v1/datasets",
    tags=["Datasets"],
)


app.include_router(
    ask_nexus_router,
    prefix="/api/v1/ask-nexus",
    tags=["Ask Nexus"],
)
# --------------------------------------------------
# AUTHENTICATION ROUTES
# --------------------------------------------------

app.include_router(
    auth_router,
    prefix="/api/v1/auth",
    tags=["Authentication"],
)
# --------------------------------------------------
# UPLOAD REQUEST SIZE PROTECTION
# --------------------------------------------------

app.add_middleware(
    UploadRequestSizeLimitMiddleware,
)

# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-CSRF-Token",
    ],
)
