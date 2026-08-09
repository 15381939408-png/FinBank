"""UI 测试共享前置条件，避免每个模块重复编写注册和登录代码。"""

from __future__ import annotations

import uuid

import pytest

from automation.clients import BankApiClient
from automation.pages.bank import DashboardPage, LoginPage


@pytest.fixture
def ui_user(driver, live_server_url, client_factory):  # type: ignore[no-untyped-def]
    """API 快速造用户数据，再由浏览器登录，兼顾速度与真实 UI 会话。"""
    # API 负责高效准备唯一用户；UUID 防止用例之间邮箱冲突。
    api: BankApiClient = client_factory()
    email = f"ui-{uuid.uuid4().hex}@example.com"
    api.register_and_login(email)
    # Selenium 负责真实登录，以便浏览器获得自己的 Session Cookie。
    page = LoginPage(driver, live_server_url)
    page.login(email)
    page.wait_for_url("/dashboard")
    return api, DashboardPage(driver, live_server_url)
