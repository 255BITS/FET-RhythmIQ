"""Session signing configuration for the Quart app and pg-simple-auth."""

import os


def load_app_secret(environment: str) -> str:
    key = os.getenv("APP_SECRET")
    if environment in {"dev", "test"}:
        return key or "development-only"
    if not key or not key.strip() or len(key.encode("utf-8")) < 32:
        raise RuntimeError("Configure APP_SECRET with at least 32 bytes before starting the web service")
    return key
