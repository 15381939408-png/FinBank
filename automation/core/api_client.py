from __future__ import annotations

import json
import logging
import uuid
from typing import Any

import requests

try:
    import allure
except ImportError:  # pragma: no cover - runtime dependency is optional outside tests
    allure = None  # type: ignore[assignment]

LOGGER = logging.getLogger("automation.api")
SENSITIVE_KEYS = {"password", "finbank_session", "csrf_token", "x-csrf-token", "cookie"}


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: "***" if key.lower() in SENSITIVE_KEYS else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


class BaseApiClient:
    """HTTP wrapper used by both live Requests sessions and FastAPI TestClient."""

    def __init__(
        self, base_url: str, session: requests.Session | Any | None = None, timeout: int = 10
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.session = session or requests.Session()
        self.timeout = timeout
        self.csrf_token: str | None = None

    def request(self, method: str, path: str, **kwargs: Any) -> Any:
        headers = dict(kwargs.pop("headers", {}))
        headers.setdefault("X-Request-ID", str(uuid.uuid4()))
        if method.upper() in {"POST", "PUT", "PATCH", "DELETE"} and self.csrf_token:
            headers.setdefault("X-CSRF-Token", self.csrf_token)
        url = f"{self.base_url}{path}"
        LOGGER.info(
            "request %s %s payload=%s", method, url, json.dumps(redact(kwargs.get("json", {})))
        )
        request_kwargs = {**kwargs, "headers": headers}
        if self.base_url.startswith("http"):
            request_kwargs["timeout"] = self.timeout
        response = self.session.request(method, url, **request_kwargs)
        LOGGER.info(
            "response %s request_id=%s", response.status_code, response.headers.get("X-Request-ID")
        )
        if response.status_code >= 400 and allure is not None:
            request_dump = {"method": method, "url": url, "json": redact(kwargs.get("json", {}))}
            try:
                response_dump = redact(response.json())
            except ValueError:
                response_dump = response.text[:4000]
            allure.attach(
                json.dumps(request_dump, ensure_ascii=False, indent=2),
                "failed-request",
                allure.attachment_type.JSON,
            )
            allure.attach(
                json.dumps(response_dump, ensure_ascii=False, indent=2),
                "failed-response",
                allure.attachment_type.JSON,
            )
        return response

    def get(self, path: str, **kwargs: Any) -> Any:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> Any:
        return self.request("POST", path, **kwargs)

    def patch(self, path: str, **kwargs: Any) -> Any:
        return self.request("PATCH", path, **kwargs)

    def delete(self, path: str, **kwargs: Any) -> Any:
        return self.request("DELETE", path, **kwargs)
