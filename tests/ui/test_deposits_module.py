"""存款模块 UI 测试：覆盖有效金额、边界值和输入校验。"""

from __future__ import annotations

from decimal import Decimal

import pytest


@pytest.mark.ui
@pytest.mark.parametrize("amount", ["0.0001", "1", "10.25", "999.9999", "10000"])
def test_valid_deposit_from_ui(ui_user, amount: str) -> None:  # type: ignore[no-untyped-def]
    """UI 发起存款，API 查询余额，实现页面与接口双重校验。"""
    # Arrange：通过 API 快速创建测试所需的 CNY 账户。
    api, page = ui_user
    account = api.create_account("CNY").json()["data"]
    # Act：通过 Selenium 在存款页面输入金额并提交。
    page.deposit(amount)
    # Assert：API 查询到的余额必须与页面提交金额完全一致。
    assert (
        api.get(f"/api/v1/accounts/{account['id']}").json()["data"]["balance"]
        == f"{Decimal(amount):.4f}"
    )


@pytest.mark.ui
@pytest.mark.parametrize("amount", ["0", "-1", "-0.0001", "10000000000000000000"])
def test_invalid_deposit_shows_validation_error(ui_user, amount: str) -> None:  # type: ignore[no-untyped-def]
    """零、负数或超长金额提交到 API 后，应显示后端参数校验错误。"""
    api, page = ui_user
    api.create_account("CNY")
    page.open("/deposits")
    page.type("deposit-amount", amount)
    page.click("deposit-submit")
    page.wait_for_text("toast", "VALIDATION_ERROR")


@pytest.mark.ui
@pytest.mark.parametrize("amount", ["0.00001", "1.00001"])
def test_five_decimal_deposit_is_blocked_by_browser(ui_user, amount: str) -> None:  # type: ignore[no-untyped-def]
    """五位小数违反 step=0.0001，应由浏览器拦截且不得改变账户余额。"""
    # Arrange：创建零余额账户并打开存款模块。
    api, page = ui_user
    account = api.create_account("CNY").json()["data"]
    page.open("/deposits")
    # Act：输入五位小数并点击提交，浏览器原生约束会阻止 submit 事件。
    page.type("deposit-amount", amount)
    page.click("deposit-submit")
    # Assert 1：检查 HTML5 validity，而不是等待不会出现的后端 toast。
    assert page.has_step_mismatch("deposit-amount")
    # Assert 2：请求没有发出，账户余额必须保持为零。
    assert api.get(f"/api/v1/accounts/{account['id']}").json()["data"]["balance"] == "0.0000"
