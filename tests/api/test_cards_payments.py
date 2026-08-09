"""卡片与支付 API 测试：绑卡、状态、限额以及批准/拒绝规则。"""

from __future__ import annotations

import pytest


@pytest.fixture
def funded_card_user(flows):  # type: ignore[no-untyped-def]
    user = flows.funded_user("CNY", "500")
    card = user.client.create_card(int(user.accounts["CNY"]["id"]), "200").json()["data"]
    return user, card


@pytest.mark.api
def test_create_and_list_masked_card(flows) -> None:  # type: ignore[no-untyped-def]
    user = flows.onboard(("CNY",))
    response = user.client.create_card(int(user.accounts["CNY"]["id"]), "1000")
    assert response.status_code == 201
    assert len(response.json()["data"]["last_four"]) == 4
    assert "card_token" not in response.json()["data"]
    assert user.client.get("/api/v1/cards").json()["data"] == [response.json()["data"]]


@pytest.mark.api
@pytest.mark.parametrize("status", ["FROZEN", "ACTIVE"])
def test_update_card_status(funded_card_user, status: str) -> None:  # type: ignore[no-untyped-def]
    user, card = funded_card_user
    response = user.client.patch(f"/api/v1/cards/{card['id']}/status", json={"status": status})
    assert response.status_code == 200
    assert response.json()["data"]["status"] == status


@pytest.mark.api
def test_cannot_create_card_for_another_user(flows) -> None:  # type: ignore[no-untyped-def]
    owner = flows.onboard(("CNY",))
    stranger = flows.onboard(("CNY",))
    assert stranger.client.create_card(int(owner.accounts["CNY"]["id"])).status_code == 404


@pytest.mark.api
def test_unknown_card_status_update_returns_404(authenticated_client) -> None:  # type: ignore[no-untyped-def]
    assert (
        authenticated_client.patch(
            "/api/v1/cards/999999/status", json={"status": "FROZEN"}
        ).status_code
        == 404
    )


@pytest.mark.api
def test_payment_is_approved_within_rules(funded_card_user) -> None:  # type: ignore[no-untyped-def]
    user, card = funded_card_user
    response = user.client.validate_payment(int(card["id"]), "100", "CNY")
    assert response.status_code == 200
    assert response.json()["data"]["result"] == "APPROVED"
    assert response.json()["data"]["reason"] is None


@pytest.mark.api
@pytest.mark.parametrize(
    ("setup", "amount", "currency", "reason"),
    [
        ("freeze", "10", "CNY", "CARD_INACTIVE"),
        ("none", "10", "USD", "CURRENCY_MISMATCH"),
        ("none", "201", "CNY", "DAILY_LIMIT_EXCEEDED"),
        ("limit-high", "501", "CNY", "INSUFFICIENT_FUNDS"),
    ],
)
def test_payment_decline_reasons(funded_card_user, setup: str, amount: str, currency: str, reason: str) -> None:  # type: ignore[no-untyped-def]
    user, card = funded_card_user
    if setup == "freeze":
        user.client.patch(f"/api/v1/cards/{card['id']}/status", json={"status": "FROZEN"})
    if setup == "limit-high":
        card = user.client.create_card(int(user.accounts["CNY"]["id"]), "1000").json()["data"]
    response = user.client.validate_payment(int(card["id"]), amount, currency)
    assert response.json()["data"]["result"] == "DECLINED"
    assert response.json()["data"]["reason"] == reason


@pytest.mark.api
def test_payment_validation_does_not_debit_balance(funded_card_user) -> None:  # type: ignore[no-untyped-def]
    user, card = funded_card_user
    user.client.validate_payment(int(card["id"]), "100", "CNY")
    assert user.client.accounts().json()["data"][0]["balance"] == "500.0000"


@pytest.mark.api
def test_card_is_private_between_users(funded_card_user, flows) -> None:  # type: ignore[no-untyped-def]
    _, card = funded_card_user
    stranger = flows.onboard(("CNY",))
    assert stranger.client.validate_payment(int(card["id"]), "10", "CNY").status_code == 404


@pytest.mark.api
@pytest.mark.parametrize("limit", ["0", "-1", "abc", "", None, "99999999999999999999"])
def test_invalid_daily_limit_is_rejected(flows, limit) -> None:  # type: ignore[no-untyped-def]
    user = flows.onboard(("CNY",))
    assert user.client.create_card(int(user.accounts["CNY"]["id"]), limit).status_code == 422


@pytest.mark.api
@pytest.mark.parametrize("amount", ["0", "-1", "abc", "", None])
def test_invalid_payment_amount_is_rejected(funded_card_user, amount) -> None:  # type: ignore[no-untyped-def]
    user, card = funded_card_user
    assert user.client.validate_payment(int(card["id"]), amount, "CNY").status_code == 422


@pytest.mark.api
@pytest.mark.parametrize("merchant", ["", "x", "m" * 101])
def test_invalid_merchant_is_rejected(funded_card_user, merchant: str) -> None:  # type: ignore[no-untyped-def]
    user, card = funded_card_user
    response = user.client.post(
        "/api/v1/payments/validate",
        json={"card_id": card["id"], "merchant": merchant, "amount": "10", "currency": "CNY"},
    )
    assert response.status_code == 422


@pytest.mark.api
@pytest.mark.parametrize("currency", ["GBP", "JPY", "", "CN"])
def test_invalid_payment_currency_is_rejected(funded_card_user, currency: str) -> None:  # type: ignore[no-untyped-def]
    user, card = funded_card_user
    assert user.client.validate_payment(int(card["id"]), "10", currency).status_code == 422
