"""交易明细 UI 测试：核对业务操作是否生成可查询的账务流水。"""

from __future__ import annotations

import pytest


@pytest.mark.ui
def test_deposit_appears_in_transaction_history(ui_user) -> None:  # type: ignore[no-untyped-def]
    """API 入金后，浏览器交易明细页应显示 DEPOSIT 和准确金额。"""
    # Arrange：创建账户并通过 API 快速准备一笔确定的存款流水。
    api, page = ui_user
    account = api.create_account("CNY").json()["data"]
    api.deposit(int(account["id"]), "88.88")
    # Act：浏览器进入独立的交易明细模块。
    page.open("/transactions")
    page.wait_for_text("transaction-list", "DEPOSIT")
    # Assert：表格同时显示业务类型与四位小数金额。
    assert "88.8800" in page.text("transaction-list")
