"""转账 API 测试：同/跨币种、汇率、余额、幂等、权限和事务失败场景。"""

from __future__ import annotations

from decimal import Decimal

import pytest

from finbank.models import Account


@pytest.fixture
def transfer_pair(flows):  # type: ignore[no-untyped-def]
    sender = flows.funded_user("CNY", "1000")
    receiver = flows.onboard(("CNY",))
    flows.connect_beneficiary(sender, receiver, "CNY")
    return sender, receiver


@pytest.mark.api
def test_same_currency_transfer_updates_both_balances(transfer_pair) -> None:  # type: ignore[no-untyped-def]
    sender, receiver = transfer_pair
    response = sender.client.transfer(
        int(sender.accounts["CNY"]["id"]), str(receiver.accounts["CNY"]["account_no"]), "125.50"
    )
    assert response.status_code == 201
    assert response.json()["data"]["exchange_rate"] == "1.00000000"
    assert sender.client.accounts().json()["data"][0]["balance"] == "874.5000"
    assert receiver.client.accounts().json()["data"][0]["balance"] == "125.5000"


CURRENCY_PAIRS = [
    ("CNY", "USD"),
    ("USD", "CNY"),
    ("CNY", "EUR"),
    ("EUR", "CNY"),
    ("USD", "EUR"),
    ("EUR", "USD"),
]


@pytest.mark.api
@pytest.mark.parametrize(("source_currency", "target_currency"), CURRENCY_PAIRS)
def test_cross_currency_transfer_uses_fixed_rate(flows, source_currency: str, target_currency: str) -> None:  # type: ignore[no-untyped-def]
    sender = flows.funded_user(source_currency, "1000")
    receiver = flows.onboard((target_currency,))
    target_no = str(receiver.accounts[target_currency]["account_no"])
    sender.client.add_beneficiary(target_no)
    response = sender.client.transfer(int(sender.accounts[source_currency]["id"]), target_no, "100")
    assert response.status_code == 201
    data = response.json()["data"]
    assert Decimal(data["target_amount"]) == (
        Decimal("100") * Decimal(data["exchange_rate"])
    ).quantize(Decimal("0.0001"))


@pytest.mark.api
@pytest.mark.parametrize(("source_currency", "target_currency"), CURRENCY_PAIRS)
def test_transfer_quote_matches_fixed_rate(flows, source_currency: str, target_currency: str) -> None:  # type: ignore[no-untyped-def]
    sender = flows.onboard((source_currency,))
    receiver = flows.onboard((target_currency,))
    response = sender.client.post(
        "/api/v1/transfers/quote",
        json={
            "from_account_id": sender.accounts[source_currency]["id"],
            "to_account_no": receiver.accounts[target_currency]["account_no"],
            "amount": "10",
        },
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert Decimal(data["target_amount"]) == (Decimal("10") * Decimal(data["rate"])).quantize(
        Decimal("0.0001")
    )


@pytest.mark.api
@pytest.mark.parametrize("amount", ["1000.0001", "1001", "9999", "999999.99"])
def test_insufficient_funds_is_rejected_without_debit(transfer_pair, amount: str) -> None:  # type: ignore[no-untyped-def]
    sender, receiver = transfer_pair
    response = sender.client.transfer(
        int(sender.accounts["CNY"]["id"]), str(receiver.accounts["CNY"]["account_no"]), amount
    )
    assert response.status_code == 409
    assert response.json()["code"] == "INSUFFICIENT_FUNDS"
    assert sender.client.accounts().json()["data"][0]["balance"] == "1000.0000"


@pytest.mark.api
@pytest.mark.parametrize("amount", ["0", "-1", "-0.0001", "abc", "", None, "99999999999999999999"])
def test_invalid_transfer_amount_is_rejected(transfer_pair, amount) -> None:  # type: ignore[no-untyped-def]
    sender, receiver = transfer_pair
    response = sender.client.transfer(
        int(sender.accounts["CNY"]["id"]), str(receiver.accounts["CNY"]["account_no"]), amount
    )
    assert response.status_code == 422


@pytest.mark.api
def test_unknown_source_account_returns_404(transfer_pair) -> None:  # type: ignore[no-untyped-def]
    sender, receiver = transfer_pair
    assert (
        sender.client.transfer(
            999999, str(receiver.accounts["CNY"]["account_no"]), "10"
        ).status_code
        == 404
    )


@pytest.mark.api
def test_unknown_target_account_returns_404(flows) -> None:  # type: ignore[no-untyped-def]
    sender = flows.funded_user()
    assert (
        sender.client.transfer(
            int(sender.accounts["CNY"]["id"]), "8800000000000000", "10"
        ).status_code
        == 404
    )


@pytest.mark.api
def test_transfer_to_same_account_is_rejected(flows) -> None:  # type: ignore[no-untyped-def]
    sender = flows.funded_user()
    response = sender.client.transfer(
        int(sender.accounts["CNY"]["id"]), str(sender.accounts["CNY"]["account_no"]), "10"
    )
    assert response.status_code == 422
    assert response.json()["code"] == "SAME_ACCOUNT"


@pytest.mark.api
def test_active_beneficiary_is_required(flows) -> None:  # type: ignore[no-untyped-def]
    sender = flows.funded_user()
    receiver = flows.onboard(("CNY",))
    response = sender.client.transfer(
        int(sender.accounts["CNY"]["id"]), str(receiver.accounts["CNY"]["account_no"]), "10"
    )
    assert response.status_code == 403
    assert response.json()["code"] == "BENEFICIARY_REQUIRED"


@pytest.mark.api
def test_transfer_is_idempotent(transfer_pair) -> None:  # type: ignore[no-untyped-def]
    sender, receiver = transfer_pair
    args = (
        int(sender.accounts["CNY"]["id"]),
        str(receiver.accounts["CNY"]["account_no"]),
        "100",
        "same-transfer-key",
    )
    first = sender.client.transfer(*args)
    second = sender.client.transfer(*args)
    assert second.json()["data"]["reference"] == first.json()["data"]["reference"]
    assert sender.client.accounts().json()["data"][0]["balance"] == "900.0000"


@pytest.mark.api
def test_transfer_idempotency_key_rejects_different_payload(transfer_pair) -> None:  # type: ignore[no-untyped-def]
    sender, receiver = transfer_pair
    source_id = int(sender.accounts["CNY"]["id"])
    target_no = str(receiver.accounts["CNY"]["account_no"])
    assert (
        sender.client.transfer(source_id, target_no, "100", "transfer-conflict-key").status_code
        == 201
    )
    response = sender.client.transfer(source_id, target_no, "101", "transfer-conflict-key")
    assert response.status_code == 409
    assert response.json()["code"] == "IDEMPOTENCY_CONFLICT"


@pytest.mark.api
def test_transfer_requires_idempotency_key(transfer_pair) -> None:  # type: ignore[no-untyped-def]
    sender, receiver = transfer_pair
    response = sender.client.post(
        "/api/v1/transfers",
        json={
            "from_account_id": sender.accounts["CNY"]["id"],
            "to_account_no": receiver.accounts["CNY"]["account_no"],
            "amount": "10",
        },
    )
    assert response.status_code == 422


@pytest.mark.api
def test_transfer_rejects_short_idempotency_key(transfer_pair) -> None:  # type: ignore[no-untyped-def]
    sender, receiver = transfer_pair
    response = sender.client.transfer(
        int(sender.accounts["CNY"]["id"]),
        str(receiver.accounts["CNY"]["account_no"]),
        "10",
        "short",
    )
    assert response.status_code == 422


@pytest.mark.api
def test_unknown_transfer_returns_404(transfer_pair) -> None:  # type: ignore[no-untyped-def]
    sender, _ = transfer_pair
    assert sender.client.get("/api/v1/transfers/missing").status_code == 404


@pytest.mark.api
def test_transfer_is_private(transfer_pair, flows) -> None:  # type: ignore[no-untyped-def]
    sender, receiver = transfer_pair
    created = sender.client.transfer(
        int(sender.accounts["CNY"]["id"]), str(receiver.accounts["CNY"]["account_no"]), "10"
    ).json()["data"]
    stranger = flows.onboard(("USD",))
    assert stranger.client.get(f"/api/v1/transfers/{created['reference']}").status_code == 404


@pytest.mark.api
def test_transfer_creates_debit_and_credit_entries(transfer_pair) -> None:  # type: ignore[no-untyped-def]
    sender, receiver = transfer_pair
    sender_id = int(sender.accounts["CNY"]["id"])
    receiver_id = int(receiver.accounts["CNY"]["id"])
    sender.client.transfer(sender_id, str(receiver.accounts["CNY"]["account_no"]), "10")
    assert (
        sender.client.get(f"/api/v1/accounts/{sender_id}/transactions").json()["data"][0][
            "direction"
        ]
        == "DEBIT"
    )
    assert (
        receiver.client.get(f"/api/v1/accounts/{receiver_id}/transactions").json()["data"][0][
            "direction"
        ]
        == "CREDIT"
    )


@pytest.mark.api
def test_cross_currency_amount_rounds_half_up(flows) -> None:  # type: ignore[no-untyped-def]
    sender = flows.funded_user("CNY", "10")
    receiver = flows.onboard(("USD",))
    number = str(receiver.accounts["USD"]["account_no"])
    sender.client.add_beneficiary(number)
    data = sender.client.transfer(int(sender.accounts["CNY"]["id"]), number, "1.2345").json()[
        "data"
    ]
    assert data["target_amount"] == "0.1728"


@pytest.mark.api
def test_cannot_transfer_from_another_users_account(flows) -> None:  # type: ignore[no-untyped-def]
    owner = flows.funded_user()
    stranger = flows.onboard(("CNY",))
    receiver = flows.onboard(("CNY",))
    stranger.client.add_beneficiary(str(receiver.accounts["CNY"]["account_no"]))
    assert (
        stranger.client.transfer(
            int(owner.accounts["CNY"]["id"]), str(receiver.accounts["CNY"]["account_no"]), "10"
        ).status_code
        == 404
    )


@pytest.mark.api
def test_inactive_target_is_rejected(transfer_pair, db) -> None:  # type: ignore[no-untyped-def]
    sender, receiver = transfer_pair
    target = db.get(Account, int(receiver.accounts["CNY"]["id"]))
    target.status = "FROZEN"
    db.commit()
    response = sender.client.transfer(
        int(sender.accounts["CNY"]["id"]), str(receiver.accounts["CNY"]["account_no"]), "10"
    )
    assert response.status_code == 409
    assert response.json()["code"] == "TARGET_INACTIVE"


@pytest.mark.api
def test_inactive_source_is_rejected(transfer_pair, db) -> None:  # type: ignore[no-untyped-def]
    sender, receiver = transfer_pair
    source = db.get(Account, int(sender.accounts["CNY"]["id"]))
    source.status = "FROZEN"
    db.commit()
    response = sender.client.transfer(
        int(sender.accounts["CNY"]["id"]), str(receiver.accounts["CNY"]["account_no"]), "10"
    )
    assert response.status_code == 409
    assert response.json()["code"] == "ACCOUNT_INACTIVE"
