from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.responses import RedirectResponse

from app.api.router import api_router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging

configure_logging()

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="PulseMonitor API",
        version="1.0.0",
        description=(
            "REST API for PulseMonitor — uptime and latency monitoring for HTTP services. "
            "Authenticate with `POST /api/auth/login` and send the token as "
            "`Authorization: Bearer <token>`."
        ),
        docs_url=f"{settings.api_prefix}/docs",
        redoc_url=f"{settings.api_prefix}/redoc",
        openapi_url=f"{settings.api_prefix}/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,  # JWT travels in the Authorization header, not cookies
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        return response

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_prefix)

    # Opening the bare API address in a browser shows the docs instead of a 404.
    @app.get("/", include_in_schema=False)
    @app.get(settings.api_prefix, include_in_schema=False)
    def root() -> RedirectResponse:
        return RedirectResponse(f"{settings.api_prefix}/docs")

    app.openapi = lambda: _openapi_with_error_envelope(app)  # type: ignore[method-assign]
    return app


def _openapi_with_error_envelope(app: FastAPI) -> dict[str, Any]:
    """FastAPI documents 422 with its default ``HTTPValidationError`` body, but this API
    returns its own envelope (``core/errors.py``). Point every 422 at ``ErrorResponse``."""
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    error_ref = {"$ref": "#/components/schemas/ErrorResponse"}
    for operations in schema.get("paths", {}).values():
        for operation in operations.values():
            response = operation.get("responses", {}).get("422")
            if response is not None:
                response["description"] = "Dados inválidos."
                response["content"] = {"application/json": {"schema": error_ref}}
    components = schema.get("components", {}).get("schemas", {})
    for unused in ("HTTPValidationError", "ValidationError"):
        components.pop(unused, None)
    app.openapi_schema = schema
    return schema


app = create_app()
