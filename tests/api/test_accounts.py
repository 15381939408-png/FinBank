"""账户 API 测试：多币种开户、唯一约束、查询、权限隔离和输入校验。"""

from __future__ import annotations

import pytest

from automation.clients import BankApiClient


@pytest.mark.api
@pytest.mark.parametrize("currency", ["CNY", "USD", "EUR"])
def test_create_supported_currency_account(
    authenticated_client: BankApiClient, currency: str
) -> None:
    response = authenticated_client.create_account(currency)
    assert response.status_code == 201
    assert response.json()["data"]["currency"] == currency
    assert response.json()["data"]["balance"] == "0.0000"


@pytest.mark.api
@pytest.mark.parametrize("currency", ["cny", "usd", "eur"])
def test_currency_is_normalized(authenticated_client: BankApiClient, currency: str) -> None:
    response = authenticated_client.create_account(currency)
    assert response.status_code == 201
    assert response.json()["data"]["currency"] == currency.upper()


@pytest.mark.api
@pytest.mark.parametrize("currency", ["CNY", "USD", "EUR"])
def test_duplicate_currency_account_is_rejected(
    authenticated_client: BankApiClient, currency: str
) -> None:
    assert authenticated_client.create_account(currency).status_code == 201
    response = authenticated_client.create_account(currency)
    assert response.status_code == 409
    assert response.json()["code"] == "ACCOUNT_EXISTS"


@pytest.mark.api
@pytest.mark.parametrize("currency", ["GBP", "JPY", "AUD", "", "CN", "USDD", "123", "$"])
def test_unsupported_currency_is_rejected(
    authenticated_client: BankApiClient, currency: str
) -> None:
    response = authenticated_client.create_account(currency)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.api
def test_list_and_get_accounts(authenticated_client: BankApiClient) -> None:
    created = [
        authenticated_client.create_account(currency).json()["data"]
        for currency in ("CNY", "USD", "EUR")
    ]
    listed = authenticated_client.accounts().json()["data"]
    assert [row["id"] for row in listed] == [row["id"] for row in created]
    detail = authenticated_client.get(f"/api/v1/accounts/{created[0]['id']}")
    assert detail.json()["data"]["account_no"] == created[0]["account_no"]


@pytest.mark.api
def test_account_numbers_are_unique(authenticated_client: BankApiClient) -> None:
    numbers = {
        authenticated_client.create_account(currency).json()["data"]["account_no"]
        for currency in ("CNY", "USD", "EUR")
    }
    assert len(numbers) == 3
    assert all(number.startswith("88") and len(number) == 16 for number in numbers)


@pytest.mark.api
def test_unknown_account_returns_404(authenticated_client: BankApiClient) -> None:
    response = authenticated_client.get("/api/v1/accounts/999999")
    assert response.status_code == 404
    assert response.json()["code"] == "ACCOUNT_NOT_FOUND"


@pytest.mark.api
def test_account_is_private_between_users(flows) -> None:  # type: ignore[no-untyped-def]
    owner = flows.onboard(("CNY",))
    stranger = flows.onboard(("CNY",))
    response = stranger.client.get(f"/api/v1/accounts/{owner.accounts['CNY']['id']}")
    assert response.status_code == 404


@pytest.mark.api
def test_new_account_has_no_transactions(authenticated_client: BankApiClient) -> None:
    account = authenticated_client.create_account("CNY").json()["data"]
    response = authenticated_client.get(f"/api/v1/accounts/{account['id']}/transactions")
    assert response.status_code == 200
    assert response.json()["data"] == []
