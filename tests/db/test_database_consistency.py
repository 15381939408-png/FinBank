"""数据库专项测试：直接核对落库、余额、双边流水、回滚和数据关联。"""

from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import func, select

from automation.db_assertions import DatabaseAssertions
from finbank.models import Account, Card, Deposit, LedgerEntry, PaymentValidation, Transfer, User


@pytest.mark.db
def test_01_registration_password_is_hashed(bank_client, db) -> None:  # type: ignore[no-untyped-def]
    email = "db-register@example.com"
    bank_client.register(email, password="Password123!")
    DatabaseAssertions(db).user_is_persisted_securely(email, "Password123!")


@pytest.mark.db
def test_02_account_has_currency_unique_constraint(flows, db) -> None:  # type: ignore[no-untyped-def]
    context = flows.onboard(("CNY", "USD", "EUR"))
    user = db.scalar(select(User).where(User.email == context.email))
    accounts = db.scalars(select(Account).where(Account.user_id == user.id)).all()
    assert {(row.currency, row.balance) for row in accounts} == {
        ("CNY", Decimal("0")),
        ("USD", Decimal("0")),
        ("EUR", Decimal("0")),
    }


@pytest.mark.db
def test_03_deposit_balance_matches_credit_ledger(flows, db) -> None:  # type: ignore[no-untyped-def]
    context = flows.onboard(("CNY",))
    account_id = int(context.accounts["CNY"]["id"])
    reference = context.client.deposit(account_id, "88.88").json()["data"]["reference"]
    db.expire_all()
    deposit = db.scalar(select(Deposit).where(Deposit.reference == reference))
    assertion = DatabaseAssertions(db)
    assertion.account_balance_is(account_id, "88.88")
    assert assertion.ledger_count("DEPOSIT", deposit.id) == 1


@pytest.mark.db
def test_04_same_currency_transfer_is_conserved(flows, db) -> None:  # type: ignore[no-untyped-def]
    sender = flows.funded_user("CNY", "100")
    receiver = flows.onboard(("CNY",))
    flows.connect_beneficiary(sender, receiver, "CNY")
    response = sender.client.transfer(
        int(sender.accounts["CNY"]["id"]), str(receiver.accounts["CNY"]["account_no"]), "25"
    )
    transfer = DatabaseAssertions(db).transfer_is_balanced(response.json()["data"]["reference"])
    assert transfer.source_amount == transfer.target_amount
    assert DatabaseAssertions(db).account_balance_is(int(sender.accounts["CNY"]["id"]), "75")
    assert DatabaseAssertions(db).account_balance_is(int(receiver.accounts["CNY"]["id"]), "25")


@pytest.mark.db
def test_05_cross_currency_transfer_stores_rate_and_amount(flows, db) -> None:  # type: ignore[no-untyped-def]
    sender = flows.funded_user("CNY", "100")
    receiver = flows.onboard(("USD",))
    sender.client.add_beneficiary(str(receiver.accounts["USD"]["account_no"]))
    reference = sender.client.transfer(
        int(sender.accounts["CNY"]["id"]), str(receiver.accounts["USD"]["account_no"]), "50"
    ).json()["data"]["reference"]
    transfer = DatabaseAssertions(db).transfer_is_balanced(reference)
    assert transfer.exchange_rate == Decimal("0.14000000")
    assert transfer.target_amount == Decimal("7.0000")


@pytest.mark.db
def test_06_failed_transfer_rolls_back_all_writes(flows, db) -> None:  # type: ignore[no-untyped-def]
    sender = flows.funded_user("CNY", "10")
    receiver = flows.onboard(("CNY",))
    flows.connect_beneficiary(sender, receiver, "CNY")
    assert (
        sender.client.transfer(
            int(sender.accounts["CNY"]["id"]), str(receiver.accounts["CNY"]["account_no"]), "11"
        ).status_code
        == 409
    )
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(Transfer)) == 0
    assert (
        db.scalar(
            select(func.count())
            .select_from(LedgerEntry)
            .where(LedgerEntry.business_type == "TRANSFER")
        )
        == 0
    )
    DatabaseAssertions(db).account_balance_is(int(sender.accounts["CNY"]["id"]), "10")


@pytest.mark.db
def test_07_idempotency_does_not_duplicate_rows(flows, db) -> None:  # type: ignore[no-untyped-def]
    context = flows.onboard(("CNY",))
    account_id = int(context.accounts["CNY"]["id"])
    context.client.deposit(account_id, "10", "db-idempotency-key")
    context.client.deposit(account_id, "10", "db-idempotency-key")
    assert db.scalar(select(func.count()).select_from(Deposit)) == 1
    assert db.scalar(select(func.count()).select_from(LedgerEntry)) == 1


@pytest.mark.db
def test_08_card_and_payment_are_related(flows, db) -> None:  # type: ignore[no-untyped-def]
    context = flows.funded_user("CNY", "100")
    card_data = context.client.create_card(int(context.accounts["CNY"]["id"]), "50").json()["data"]
    validation_data = context.client.validate_payment(int(card_data["id"]), "25", "CNY").json()[
        "data"
    ]
    card = db.get(Card, card_data["id"])
    payment = db.get(PaymentValidation, validation_data["id"])
    assert payment.card_id == card.id
    assert payment.result == "APPROVED"
