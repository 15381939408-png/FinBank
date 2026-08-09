"""收款人模块 UI 测试：验证有效收款人和未知账号错误处理。"""

from __future__ import annotations

import pytest


@pytest.mark.ui
@pytest.mark.parametrize("name", ["Alice", "Bob Smith", "测试用户", "Receiver-01"])
def test_add_beneficiary_from_ui(ui_user, flows, name: str) -> None:  # type: ignore[no-untyped-def]
    """准备真实接收方账户，通过页面保存后检查收款人列表。"""
    # Arrange：业务流创建另一个用户及其 CNY 账户。
    _, page = ui_user
    receiver = flows.onboard(("CNY",))
    number = str(receiver.accounts["CNY"]["account_no"])
    # Act：当前用户通过收款人页面保存对方账号。
    page.add_beneficiary(name, number)
    # Assert：列表应立即展示新收款人。
    assert name in page.text("beneficiary-list")


@pytest.mark.ui
@pytest.mark.parametrize("account_no", ["8800000000000000", "1234567890", "9999999999999999"])
def test_unknown_beneficiary_account_shows_error(ui_user, account_no: str) -> None:  # type: ignore[no-untyped-def]
    """数据库中不存在的账号不能保存为收款人。"""
    _, page = ui_user
    page.open("/beneficiaries")
    page.type("beneficiary-name", "Unknown")
    page.type("beneficiary-account", account_no)
    page.click("beneficiary-submit")
    page.wait_for_text("toast", "TARGET_NOT_FOUND")
