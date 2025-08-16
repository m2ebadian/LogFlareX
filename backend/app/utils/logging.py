"""
logging.py
==================
Centralized logging configuration for LogFlareX.

- Uses structured JSON logs (production-ready).
- Automatically includes timestamp, log level, and message.
- Reads log level from environment variables.
"""

import logging
import json
import sys
from datetime import datetime
from app.config import settings  # We already have config.py handling envs

class JsonFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        log_object = {
            "timestamp": datetime.utcnow().isoformat() + "Z",  # UTC ISO format
            "level": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
        }
        # Attach extra fields (if added with logger.info(..., extra={}))
        if hasattr(record, "extra_data"):
            log_object.update(record.extra_data)
        return json.dumps(log_object)


def get_logger(name: str) -> logging.Logger:
    """
    Returns a logger instance with JSON formatting.
    Ensures no duplicate handlers are attached (important in FastAPI reloads).
    """
    logger = logging.getLogger(name)

    if not logger.handlers:  # Prevent duplicate handlers (especially with Uvicorn reload)
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())

        logger.addHandler(handler)
        logger.setLevel(settings.LOG_LEVEL.upper())  # Read from .env (e.g., INFO, DEBUG)
        logger.propagate = False  # Avoid duplicate logs from root logger

    return logger


# Default app-wide logger
logger = get_logger("logflarex")
