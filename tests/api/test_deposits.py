"""存款 API 测试：余额变化、幂等、交易流水、权限与金额边界。"""

from __future__ import annotations

import pytest


@pytest.fixture
def cny_user(flows):  # type: ignore[no-untyped-def]
    return flows.onboard(("CNY",))


@pytest.mark.api
def test_deposit_updates_balance(cny_user) -> None:  # type: ignore[no-untyped-def]
    account = cny_user.accounts["CNY"]
    response = cny_user.client.deposit(int(account["id"]), "100.1256")
    assert response.status_code == 201
    assert response.json()["data"]["amount"] == "100.1256"
    assert cny_user.client.accounts().json()["data"][0]["balance"] == "100.1256"


@pytest.mark.api
def test_deposit_is_idempotent(cny_user) -> None:  # type: ignore[no-untyped-def]
    account_id = int(cny_user.accounts["CNY"]["id"])
    first = cny_user.client.deposit(account_id, "50", "same-deposit-key")
    second = cny_user.client.deposit(account_id, "50", "same-deposit-key")
    assert second.json()["data"]["reference"] == first.json()["data"]["reference"]
    assert cny_user.client.accounts().json()["data"][0]["balance"] == "50.0000"


@pytest.mark.api
def test_deposit_idempotency_key_rejects_different_payload(cny_user) -> None:  # type: ignore[no-untyped-def]
    account_id = int(cny_user.accounts["CNY"]["id"])
    assert cny_user.client.deposit(account_id, "50", "deposit-conflict-key").status_code == 201
    response = cny_user.client.deposit(account_id, "51", "deposit-conflict-key")
    assert response.status_code == 409
    assert response.json()["code"] == "IDEMPOTENCY_CONFLICT"


@pytest.mark.api
def test_deposit_creates_credit_transaction(cny_user) -> None:  # type: ignore[no-untyped-def]
    account_id = int(cny_user.accounts["CNY"]["id"])
    cny_user.client.deposit(account_id, "25")
    entries = cny_user.client.get(f"/api/v1/accounts/{account_id}/transactions").json()["data"]
    assert len(entries) == 1
    assert entries[0]["direction"] == "CREDIT"
    assert entries[0]["balance_after"] == "25.0000"


@pytest.mark.api
def test_get_deposit_by_reference(cny_user) -> None:  # type: ignore[no-untyped-def]
    account_id = int(cny_user.accounts["CNY"]["id"])
    created = cny_user.client.deposit(account_id, "25").json()["data"]
    fetched = cny_user.client.get(f"/api/v1/deposits/{created['reference']}")
    assert fetched.status_code == 200
    assert fetched.json()["data"] == created


@pytest.mark.api
def test_unknown_deposit_returns_404(cny_user) -> None:  # type: ignore[no-untyped-def]
    assert cny_user.client.get("/api/v1/deposits/missing").status_code == 404


@pytest.mark.api
def test_deposit_is_private_between_users(cny_user, flows) -> None:  # type: ignore[no-untyped-def]
    account_id = int(cny_user.accounts["CNY"]["id"])
    reference = cny_user.client.deposit(account_id, "25").json()["data"]["reference"]
    stranger = flows.onboard(("USD",))
    assert stranger.client.get(f"/api/v1/deposits/{reference}").status_code == 404


@pytest.mark.api
def test_unknown_deposit_account_returns_404(authenticated_client) -> None:  # type: ignore[no-untyped-def]
    assert authenticated_client.deposit(999999, "10").status_code == 404


@pytest.mark.api
def test_cannot_deposit_to_another_users_account(flows) -> None:  # type: ignore[no-untyped-def]
    owner = flows.onboard(("CNY",))
    stranger = flows.onboard(("CNY",))
    response = stranger.client.deposit(int(owner.accounts["CNY"]["id"]), "10")
    assert response.status_code == 404


@pytest.mark.api
def test_deposit_requires_idempotency_key(cny_user) -> None:  # type: ignore[no-untyped-def]
    response = cny_user.client.post(
        "/api/v1/deposits", json={"account_id": cny_user.accounts["CNY"]["id"], "amount": "10"}
    )
    assert response.status_code == 422


@pytest.mark.api
@pytest.mark.parametrize("amount", ["0", "-1", "-0.0001", "abc", "", None, "99999999999999999999"])
def test_invalid_deposit_amount_is_rejected(cny_user, amount) -> None:  # type: ignore[no-untyped-def]
    response = cny_user.client.deposit(int(cny_user.accounts["CNY"]["id"]), amount)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
