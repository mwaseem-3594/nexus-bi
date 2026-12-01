
from fastapi import FastAPI
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError

# API routers
from backend.app.api.routes.uploads import router as uploads_router
from backend.app.api.routes.analysis import router as analysis_router
from backend.app.api.routes.auth import router as auth_router

# Centralized exception handlers
from backend.app.core.exception_handlers import (
    http_exception_handler,
    validation_exception_handler,
    unexpected_exception_handler,
)


# --------------------------------------------------
# CREATE FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="Nexus BI API",
    description="Business Intelligence and Decision Intelligence Platform",
    version="0.1.0",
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
# DATASET ROUTES
# --------------------------------------------------

app.include_router(
    uploads_router,
    prefix="/api/v1/datasets",
    tags=["Datasets"],
)


# --------------------------------------------------
# ANALYSIS ROUTES
# --------------------------------------------------

app.include_router(
    analysis_router,
    prefix="/api/v1/datasets",
    tags=["Analysis"],
)


# --------------------------------------------------
# AUTHENTICATION ROUTES
# --------------------------------------------------

app.include_router(
    auth_router,
    prefix="/api/v1/auth",
    tags=["Authentication"],
)
