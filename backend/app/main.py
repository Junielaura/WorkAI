import logging
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse

from app.api.v1.router import api_router
from app.core import metrics
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.core.logging import setup_logging

logger = logging.getLogger("smartwork")


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging(settings.DEBUG)
    Path(settings.STORAGE_DIR).mkdir(parents=True, exist_ok=True)
    logger.info("SmartWork AI API starting", extra={"environment": settings.ENVIRONMENT})
    yield
    logger.info("SmartWork AI API stopping")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Plateforme SaaS intelligente de productivité documentaire.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        if request.url.path != "/metrics":
            metrics.observe(request.method, request.url.path, response.status_code)
        return response

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "internal_error", "message": "Internal server error"}},
        )

    app.include_router(api_router, prefix="/api/v1")

    @app.get("/metrics", include_in_schema=False)
    def prometheus_metrics() -> PlainTextResponse:
        return PlainTextResponse(
            metrics.render(settings.APP_VERSION),
            media_type="text/plain; version=0.0.4",
        )

    @app.get("/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok", "version": settings.APP_VERSION}

    @app.get("/api/v1/health", tags=["health"])
    def health_v1() -> dict[str, str]:
        return {"status": "ok", "version": settings.APP_VERSION}

    @app.get("/", tags=["root"])
    def root() -> dict[str, str]:
        return {"name": settings.APP_NAME, "version": settings.APP_VERSION, "docs": "/docs"}

    return app


app = create_app()
