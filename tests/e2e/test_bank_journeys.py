"""五条 E2E 业务旅程：使用浏览器操作，并用 API/数据库完成跨层断言。"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import func, select

from automation.clients import BankApiClient
from automation.db_assertions import DatabaseAssertions
from automation.pages.bank import CardsPage, DashboardPage, LoginPage, PaymentsPage, RegisterPage
from automation.pages.base import BasePage
from finbank.models import Account, AuditLog, LedgerEntry, PaymentValidation, User


def browser_login(driver, base_url: str, email: str) -> DashboardPage:  # type: ignore[no-untyped-def]
    page = LoginPage(driver, base_url)
    page.login(email)
    page.wait_for_url("/dashboard")
    return DashboardPage(driver, base_url)


@pytest.mark.e2e
@pytest.mark.serial
def test_01_register_login_and_open_three_accounts(driver, live_server_url, client_factory, db) -> None:  # type: ignore[no-untyped-def]
    email = f"e2e-register-{uuid.uuid4().hex}@example.com"
    RegisterPage(driver, live_server_url).register(email, "E2E User")
    BasePage(driver, live_server_url).wait_for_url("/login")
    page = browser_login(driver, live_server_url, email)
    for currency in ("CNY", "USD", "EUR"):
        page.create_account(currency)
    user = db.scalar(select(User).where(User.email == email))
    db.expire_all()
    accounts = db.scalars(select(Account).where(Account.user_id == user.id)).all()
    assert {row.currency for row in accounts} == {"CNY", "USD", "EUR"}


@pytest.mark.e2e
@pytest.mark.serial
def test_02_api_open_ui_deposit_database_assert(driver, live_server_url, client_factory, db) -> None:  # type: ignore[no-untyped-def]
    api: BankApiClient = client_factory()
    email = f"e2e-deposit-{uuid.uuid4().hex}@example.com"
    api.register_and_login(email)
    account = api.create_account("CNY").json()["data"]
    page = browser_login(driver, live_server_url, email)
    page.deposit("88.88")
    DatabaseAssertions(db).account_balance_is(int(account["id"]), "88.88")
    assert (
        db.scalar(
            select(func.count())
            .select_from(LedgerEntry)
            .where(LedgerEntry.business_type == "DEPOSIT")
        )
        == 1
    )


@pytest.mark.e2e
@pytest.mark.serial
def test_03_ui_same_currency_transfer_database_assert(driver, live_server_url, flows, db) -> None:  # type: ignore[no-untyped-def]
    sender = flows.funded_user("CNY", "100")
    receiver = flows.onboard(("CNY",))
    number = str(receiver.accounts["CNY"]["account_no"])
    sender.client.add_beneficiary(number)
    page = browser_login(driver, live_server_url, sender.email)
    page.transfer(number, "25")
    reference = sender.client.get(
        f"/api/v1/accounts/{sender.accounts['CNY']['id']}/transactions"
    ).json()["data"][0]["business_id"]
    assert DatabaseAssertions(db).ledger_count("TRANSFER", int(reference)) == 2
    DatabaseAssertions(db).account_balance_is(int(sender.accounts["CNY"]["id"]), "75")
    DatabaseAssertions(db).account_balance_is(int(receiver.accounts["CNY"]["id"]), "25")


@pytest.mark.e2e
@pytest.mark.serial
def test_04_cross_currency_transfer_keeps_rate_and_ledger(driver, live_server_url, flows, db) -> None:  # type: ignore[no-untyped-def]
    sender = flows.funded_user("CNY", "100")
    receiver = flows.onboard(("USD",))
    number = str(receiver.accounts["USD"]["account_no"])
    sender.client.add_beneficiary(number)
    page = browser_login(driver, live_server_url, sender.email)
    page.transfer(number, "50")
    DatabaseAssertions(db).account_balance_is(int(sender.accounts["CNY"]["id"]), "50")
    DatabaseAssertions(db).account_balance_is(int(receiver.accounts["USD"]["id"]), "7")


@pytest.mark.e2e
@pytest.mark.serial
def test_05_bind_card_validate_payment_and_audit(driver, live_server_url, client_factory, db) -> None:  # type: ignore[no-untyped-def]
    api: BankApiClient = client_factory()
    email = f"e2e-card-{uuid.uuid4().hex}@example.com"
    api.register_and_login(email)
    account = api.create_account("CNY").json()["data"]
    api.deposit(int(account["id"]), "100")
    browser_login(driver, live_server_url, email)
    CardsPage(driver, live_server_url).create_card("50")
    PaymentsPage(driver, live_server_url).validate_payment("25")
    db.expire_all()
    validation = db.scalar(select(PaymentValidation).order_by(PaymentValidation.id.desc()))
    assert validation.result == "APPROVED"
    audit = db.scalar(select(AuditLog).where(AuditLog.action == "PAYMENT_VALIDATED"))
    assert audit is not None
    assert audit.resource == f"payment:{validation.id}"
