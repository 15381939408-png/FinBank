"""支付模块 UI 测试：展示批准与拒绝结果；支付校验本身不真实扣款。"""

from __future__ import annotations

import pytest


@pytest.mark.ui
@pytest.mark.parametrize("amount", ["1", "50"])
def test_approved_payment_from_ui(ui_user, amount: str) -> None:  # type: ignore[no-untyped-def]
    """余额、卡片状态、币种和限额均满足时应显示 APPROVED。"""
    # Arrange：创建有余额的账户和处于 ACTIVE 状态的卡片。
    api, page = ui_user
    account = api.create_account("CNY").json()["data"]
    api.deposit(int(account["id"]), "100")
    api.create_card(int(account["id"]), "100")
    # Act：通过支付页提交商户支付授权校验。
    page.open("/payments")
    page.type("payment-amount", amount)
    page.click("payment-submit")
    # Assert：右侧结果区展示 APPROVED。
    page.wait_for_text("payment-result", "APPROVED")


@pytest.mark.ui
def test_frozen_card_payment_is_declined(ui_user) -> None:  # type: ignore[no-untyped-def]
    """冻结卡仍可提交校验，但业务结果必须是 DECLINED。"""
    api, page = ui_user
    account = api.create_account("CNY").json()["data"]
    api.deposit(int(account["id"]), "100")
    card = api.create_card(int(account["id"]), "100").json()["data"]
    api.patch(f"/api/v1/cards/{card['id']}/status", json={"status": "FROZEN"})
    page.open("/payments")
    page.type("payment-amount", "10")
    page.click("payment-submit")
    page.wait_for_text("payment-result", "DECLINED")
