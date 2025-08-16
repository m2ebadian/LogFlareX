from fastapi import FastAPI
from .database import init_db
from .routes import logs_routes, alerts_routes
from prometheus_fastapi_instrumentator import Instrumentator
from prometheus_client import Counter
from .metrics import error_log_counter
from .config import settings
from .utils.logging import logger



def create_app() -> FastAPI:
    """
    Application factory for creating a FastAPI instance.

    Returns:
        FastAPI: Configured FastAPI application instance.
    """
    app = FastAPI(
        title=settings.APP_NAME,
        description=settings.APP_ENV,
        version=settings.APP_VERSION,
    )

    # Add Prometheus
    Instrumentator().instrument(app).expose(app)

    # Register startup & shutdown events
    @app.on_event("startup")
    async def on_startup():
        """Run when the application starts."""
        logger.info("Starting LogflareX backend...", extra={"environment": settings.APP_ENV})
        init_db()
        logger.info("Database initialized successfully.")

    @app.on_event("shutdown")
    async def on_shutdown():
        """Run when the application shuts down."""
        logger.info("Shutting down LogflareX backend...")

    # Register Routers
    app.include_router(logs_routes.router)
    app.include_router(alerts_routes.router)

    # Health check endpoint
    @app.get("/health")
    async def health_check():
        logger.debug("Health check endpoint called.")
        return {"status": "ok", "environment": settings.APP_ENV}

    # Root endpoint
    @app.get("/")
    async def root():
        logger.info("Root endpoint hit.")
        return {"message": f"{settings.APP_NAME} API is running"}

    return app


# Create the app instance (used by Uvicorn)
app = create_app()