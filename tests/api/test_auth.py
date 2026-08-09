"""认证 API 测试：注册、登录、退出、Cookie/CSRF、权限与输入边界。"""

from __future__ import annotations

import uuid

import pytest

from automation.clients import BankApiClient


@pytest.mark.api
def test_health_and_ready(test_client) -> None:  # type: ignore[no-untyped-def]
    assert test_client.get("/health").json() == {"status": "ok"}
    assert test_client.get("/ready").json() == {"status": "ready"}


@pytest.mark.api
def test_register_login_me_logout(bank_client: BankApiClient) -> None:
    """完整验证注册、登录、查询当前用户、退出和退出后的权限失效。"""
    # Arrange：UUID 让每次执行都使用唯一邮箱，用例之间互不污染。
    email = f"auth-{uuid.uuid4().hex}@example.com"
    # Act + Assert 1：注册成功必须返回 HTTP 201。
    assert bank_client.register(email).status_code == 201
    # Act + Assert 2：登录成功并取得写接口需要的 CSRF Token。
    login = bank_client.login(email)
    assert login.status_code == 200
    assert login.json()["data"]["csrf_token"]
    # Assert 3：Session Cookie 被客户端复用，所以 /me 能识别当前用户。
    assert bank_client.get("/api/v1/auth/me").json()["data"]["email"] == email
    # Act + Assert 4：退出后同一个客户端再次访问 /me 应返回 401。
    assert bank_client.post("/api/v1/auth/logout").status_code == 200
    assert bank_client.get("/api/v1/auth/me").status_code == 401


@pytest.mark.api
def test_duplicate_email_is_rejected(bank_client: BankApiClient) -> None:
    email = f"duplicate-{uuid.uuid4().hex}@example.com"
    assert bank_client.register(email).status_code == 201
    response = bank_client.register(email.upper())
    assert response.status_code == 409
    assert response.json()["code"] == "EMAIL_EXISTS"


@pytest.mark.api
def test_invalid_credentials_are_generic(bank_client: BankApiClient) -> None:
    response = bank_client.login("missing@example.com", "WrongPassword")
    assert response.status_code == 401
    assert response.json()["code"] == "INVALID_CREDENTIALS"


@pytest.mark.api
@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"email": "bad", "username": "User", "password": "Password123!"}, "email"),
        ({"email": "a@example.com", "username": "x", "password": "Password123!"}, "username"),
        ({"email": "a@example.com", "username": "User", "password": "short"}, "password"),
        ({"email": "a@example.com", "username": "", "password": "Password123!"}, "username"),
        ({"email": "", "username": "User", "password": "Password123!"}, "email"),
        ({"username": "User", "password": "Password123!"}, "email"),
        ({"email": "a@example.com", "password": "Password123!"}, "username"),
        ({"email": "a@example.com", "username": "User"}, "password"),
    ],
)
def test_registration_validation(
    bank_client: BankApiClient, payload: dict[str, str], field: str
) -> None:
    response = bank_client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert field in str(response.json()["details"])


@pytest.mark.api
@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/auth/me",
        "/api/v1/accounts",
        "/api/v1/accounts/999",
        "/api/v1/accounts/999/transactions",
        "/api/v1/beneficiaries",
        "/api/v1/fx/rates",
        "/api/v1/cards",
        "/api/v1/transfers/missing",
    ],
)
def test_read_endpoints_require_authentication(bank_client: BankApiClient, path: str) -> None:
    response = bank_client.get(path)
    assert response.status_code == 401
    assert response.json()["code"] == "AUTH_REQUIRED"


@pytest.mark.api
@pytest.mark.parametrize(
    "path,payload",
    [
        ("/api/v1/accounts", {"currency": "CNY"}),
        ("/api/v1/beneficiaries", {"account_no": "8800000000000000", "name": "X"}),
        ("/api/v1/deposits", {"account_id": 1, "amount": "1"}),
        (
            "/api/v1/transfers",
            {"from_account_id": 1, "to_account_no": "8800000000000000", "amount": "1"},
        ),
        ("/api/v1/cards", {"account_id": 1, "daily_limit": "10"}),
    ],
)
def test_write_endpoints_require_authentication(
    bank_client: BankApiClient, path: str, payload: dict[str, object]
) -> None:
    response = bank_client.post(path, json=payload, headers={"Idempotency-Key": "unauth-key-123"})
    assert response.status_code == 401


@pytest.mark.api
def test_csrf_is_required_after_login(authenticated_client: BankApiClient) -> None:
    authenticated_client.csrf_token = None
    response = authenticated_client.post("/api/v1/accounts", json={"currency": "CNY"})
    assert response.status_code == 403
    assert response.json()["code"] == "CSRF_INVALID"
