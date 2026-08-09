"""账户模块 UI 测试：验证开户、币种唯一性以及账户卡片展示。"""

from __future__ import annotations

import pytest


@pytest.mark.ui
@pytest.mark.parametrize("currency", ["CNY", "USD", "EUR"])
def test_create_currency_account_from_ui(ui_user, currency: str) -> None:  # type: ignore[no-untyped-def]
    """页面创建账户后，再通过 API 查询验证业务数据确实保存。"""
    # Arrange（准备）：ui_user 已完成注册和浏览器登录。
    api, page = ui_user
    # Act（操作）：在真实账户页面选择币种并开户。
    page.create_account(currency)
    # Assert（断言）：使用 API 从另一层确认开户结果。
    assert api.accounts().json()["data"][0]["currency"] == currency


@pytest.mark.ui
@pytest.mark.parametrize("currency", ["CNY", "USD", "EUR"])
def test_duplicate_account_shows_business_error(ui_user, currency: str) -> None:  # type: ignore[no-untyped-def]
    """同一用户重复创建相同币种账户时，页面应显示 ACCOUNT_EXISTS。"""
    _, page = ui_user
    page.create_account(currency)
    page.select_text("currency-select", currency)
    page.click("create-account")
    page.wait_for_text("toast", "ACCOUNT_EXISTS")


@pytest.mark.ui
@pytest.mark.parametrize("currency", ["CNY", "USD", "EUR"])
def test_account_card_displays_currency_and_zero_balance(ui_user, currency: str) -> None:  # type: ignore[no-untyped-def]
    """新账户卡片应展示币种，并以零余额开始。"""
    _, page = ui_user
    page.create_account(currency)
    assert currency in page.text("account-list")
    assert "0.00" in page.text("account-list")
