import secrets

from fastapi import Header, HTTPException, status

from . import config


def require_api_key(x_api_key: str | None = Header(default=None)):
    """Only enforced when API_KEY is configured, so local dev works without one."""
    if not config.API_KEY:
        return
    if x_api_key is None or not secrets.compare_digest(x_api_key.encode(), config.API_KEY.encode()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing API key")
