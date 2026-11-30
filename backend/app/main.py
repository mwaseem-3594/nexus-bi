from fastapi import FastAPI
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError

from backend.app.api.routes.uploads import router as uploads_router
from backend.app.api.routes.analysis import router as analysis_router

from backend.app.core.exception_handlers import (
    http_exception_handler,
    validation_exception_handler,
    unexpected_exception_handler,
)


app = FastAPI(
    title="Nexus BI API",
    description="Business Intelligence and Decision Intelligence Platform",
    version="0.1.0",
)


# Register centralized exception handlers.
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


@app.get("/")
def root():
    return {
        "message": "Welcome to Nexus BI API",
        "status": "running",
        "version": "0.1.0",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "Nexus BI Backend",
    }


app.include_router(
    uploads_router,
    prefix="/api/v1/datasets",
    tags=["Datasets"],
)

app.include_router(
    analysis_router,
    prefix="/api/v1/datasets",
    tags=["Analysis"],
)
