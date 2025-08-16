from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Literal

class Settings(BaseSettings):
    APP_NAME: str = "LogFlareX"
    APP_ENV: Literal["development", "staging", "production"] = "development"
    DATABASE_URL: str
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

@lru_cache()
def get_settings() -> Settings:
    """Cache settings to avoid reloading env vars repeatedly."""
    s = Settings()
    if not s.DATABASE_URL:
        raise ValueError("DATABASE_URL is missing. Check .env file.")
    return s

settings = get_settings()