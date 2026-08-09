from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class TestSettings:
    base_url: str = os.getenv("BASE_URL", "http://127.0.0.1:8000")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./finbank.db")
    headless: bool = os.getenv("HEADLESS", "true").lower() == "true"
    remote_webdriver_url: str | None = os.getenv("REMOTE_WEBDRIVER_URL")
    timeout_seconds: int = int(os.getenv("TEST_TIMEOUT", "10"))


settings = TestSettings()
