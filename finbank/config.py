from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    app_env: str
    app_secret: str
    database_url: str
    session_ttl_minutes: int
    cookie_secure: bool

    @property
    def is_test(self) -> bool:
        return self.app_env == "test"


@lru_cache
def get_settings() -> Settings:
    return Settings(
        app_env=os.getenv("APP_ENV", "development"),
        app_secret=os.getenv("APP_SECRET", "local-development-only-secret"),
        database_url=os.getenv("DATABASE_URL", "sqlite:///./finbank.db"),
        session_ttl_minutes=int(os.getenv("SESSION_TTL_MINUTES", "120")),
        cookie_secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
    )
