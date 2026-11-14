import os

from dotenv import load_dotenv

load_dotenv()


def _int_env(name, default):
    value = os.getenv(name)
    if value is None or value == "":
        return default
    return int(value)


# Falls back to a local SQLite file so the API can run without Postgres during development.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./logflarex.db")

# If set, POST /logs and /logs/batch require an X-API-Key header with this value.
API_KEY = os.getenv("API_KEY", "")

# Logs older than this are deleted by the background worker. 0 disables cleanup.
RETENTION_DAYS = _int_env("RETENTION_DAYS", 30)

# How often (seconds) the background worker evaluates alert rules.
ALERT_CHECK_INTERVAL = _int_env("ALERT_CHECK_INTERVAL", 30)

# Set to 0 to turn off the background worker (the tests do this).
ENABLE_WORKER = os.getenv("ENABLE_WORKER", "1") == "1"
