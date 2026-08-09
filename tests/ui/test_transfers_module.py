"""转账模块 UI 测试：覆盖正常转账、余额不足和收款人选择。"""

from __future__ import annotations

from decimal import Decimal

import pytest


@pytest.mark.ui
@pytest.mark.parametrize("amount", ["0.0001", "1", "10", "25.25", "100"])
def test_same_currency_transfer_from_ui(ui_user, flows, amount: str) -> None:  # type: ignore[no-untyped-def]
    """页面完成 CNY 转账后，通过 API 核对转出账户余额。"""
    # Arrange：为发送方充值 1000，并创建、保存接收方账户。
    api, page = ui_user
    source = api.create_account("CNY").json()["data"]
    api.deposit(int(source["id"]), "1000")
    receiver = flows.onboard(("CNY",))
    number = str(receiver.accounts["CNY"]["account_no"])
    api.add_beneficiary(number)
    # Act：Selenium 在转账页填写接收账号和金额。
    page.transfer(number, amount)
    # Assert：发送方余额应准确扣减，不使用浮点数比较。
    assert Decimal(api.accounts().json()["data"][0]["balance"]) == Decimal("1000") - Decimal(amount)


@pytest.mark.ui
@pytest.mark.parametrize("amount", ["1000.0001", "1001", "9999"])
def test_insufficient_transfer_shows_error(ui_user, flows, amount: str) -> None:  # type: ignore[no-untyped-def]
    """金额超过可用余额时，页面必须显示 INSUFFICIENT_FUNDS。"""
    api, page = ui_user
    source = api.create_account("CNY").json()["data"]
    api.deposit(int(source["id"]), "1000")
    receiver = flows.onboard(("CNY",))
    number = str(receiver.accounts["CNY"]["account_no"])
    api.add_beneficiary(number)
    page.open("/transfers")
    page.type("transfer-target", number)
    page.type("transfer-amount", amount)
    page.click("transfer-submit")
    page.wait_for_text("toast", "INSUFFICIENT_FUNDS")


@pytest.mark.ui
def test_saved_beneficiary_can_fill_transfer_target(ui_user, flows) -> None:  # type: ignore[no-untyped-def]
    """选择已保存收款人时，页面应自动填入其银行账号。"""
    api, page = ui_user
    api.create_account("CNY")
    receiver = flows.onboard(("CNY",))
    number = str(receiver.accounts["CNY"]["account_no"])
    api.add_beneficiary(number, "工资账户")
    page.open("/transfers")
    page.select_value("transfer-beneficiary", number)
    assert page.value("transfer-target") == number
