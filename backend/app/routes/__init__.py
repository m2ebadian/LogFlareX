"""
Routes Package
==============

Contains all API route handlers (FastAPI routers).
"""

from .alerts_routes import router as alerts_router
from .logs_routes import router as logs_router

__all__ = ["alerts_router", "logs_router"]