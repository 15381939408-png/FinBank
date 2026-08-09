"""卡片模块 UI 测试：验证借记卡创建以及 ACTIVE/FROZEN 状态切换。"""

from __future__ import annotations

import pytest


@pytest.mark.ui
@pytest.mark.parametrize("limit", ["100", "1000"])
def test_create_card_from_ui(ui_user, limit: str) -> None:  # type: ignore[no-untyped-def]
    """绑定账户创建卡片后，只展示脱敏卡号末四位。"""
    # Arrange：卡片必须绑定当前用户的有效账户。
    api, page = ui_user
    api.create_account("CNY")
    # Act：页面设置每日限额并申请卡片。
    page.open("/cards")
    page.type("card-limit", limit)
    page.click("card-submit")
    page.wait_for_text("toast", "操作成功")
    # Assert：卡片列表只显示掩码，不暴露完整敏感卡号。
    assert "••••" in page.text("card-list")


@pytest.mark.ui
def test_card_can_be_frozen_from_ui(ui_user) -> None:  # type: ignore[no-untyped-def]
    """点击冻结按钮后，卡片状态应刷新为 FROZEN。"""
    api, page = ui_user
    account = api.create_account("CNY").json()["data"]
    api.create_card(int(account["id"]), "100")
    page.open("/cards")
    page.click("card-status-toggle")
    page.wait_for_text("card-list", "FROZEN")
