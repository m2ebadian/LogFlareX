"""
LogFlareX Application Package
=============================

This package contains the FastAPI application, routes, database models, and supporting modules.
"""

from .main import create_app
from .config import settings

# Metadata (derived from settings to avoid duplication)
__version__ = settings.APP_VERSION
__app_name__ = settings.APP_NAME
__description__ = settings.APP_ENV

# Create a default app instance (used by Uvicorn or quick imports)
app = create_app()

__all__ = ["__version__", "__app_name__", "__description__", "app", "create_app"]
