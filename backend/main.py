import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Response
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from fastapi.middleware.cors import CORSMiddleware
from backend.core.config import settings
from backend.core.logging import setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        from backend.database.session import engine
        from backend.models import Base
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    except Exception as e:
        logging.getLogger(__name__).warning(f"DB table auto-init skipped: {e}")
    yield


def create_app() -> FastAPI:
    # Setup structured logging
    setup_logging(settings.ENVIRONMENT)
    logger = logging.getLogger(__name__)
    logger.info(f"Starting {settings.PROJECT_NAME} in {settings.ENVIRONMENT} mode.")

    app = FastAPI(
        title=settings.PROJECT_NAME,
        openapi_url=f"{settings.API_V1_STR}/openapi.json",
        description="Autonomous AutoFixOps DevOps Pipeline Agent API",
        lifespan=lifespan,
    )

    # Setup CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Observability
    from backend.core.telemetry import setup_telemetry
    setup_telemetry(app)

    # API Routers will be included here
    from backend.api.v1 import api_router
    app.include_router(api_router, prefix=settings.API_V1_STR)
    
    @app.get("/")
    async def root():
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/docs")

    @app.get("/health")
    async def health_check():
        return {
            "status": "ok",
            "environment": settings.ENVIRONMENT,
            "llm_provider": "gemini",
            "llm_model": settings.GEMINI_MODEL,
            "llm_configured": bool(settings.GEMINI_API_KEY),
            "webhook_secret_configured": bool(settings.GITHUB_WEBHOOK_SECRET),
        }

    @app.get("/metrics")
    async def metrics():
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app

app = create_app()
