import logging 
from datetime import datetime

logging = logging.getLogger("logflarex.utils")


def format_timestamp(timestamp: datetime) -> str:
    return timestamp.astimezone().isoformat()



def safe_iint(value: str, default: int = 0) -> int:
    try:
        return int(value)
    except (ValueError, TypeError):
        logging.warning(f"Failed to convert '{value}' to int, using default {default}")
        return default



def log_interval_event(message: str, level: str = "info"):
    log_func = getattr(logging, level, logging.info)
    log_func(F"[LogFlareX Internal] {message}")
    