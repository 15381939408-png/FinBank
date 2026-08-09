"""认证与导航 UI 测试：覆盖首页、注册登录、访问控制和模块路由。"""

from __future__ import annotations

import uuid

import pytest

from automation.pages.bank import LoginPage, RegisterPage
from automation.pages.base import BasePage


@pytest.mark.ui
def test_home_page_has_product_message(driver, live_server_url) -> None:  # type: ignore[no-untyped-def]
    """匿名用户打开首页时，应看到品牌名称和开始体验入口。"""
    page = BasePage(driver, live_server_url)
    page.open("/")
    assert "FinBank" in page.title()
    assert page.visible("get-started")


@pytest.mark.ui
@pytest.mark.parametrize(
    ("testid", "expected"), [("login-link", "/login"), ("register-link", "/register")]
)
def test_home_navigation(driver, live_server_url, testid: str, expected: str) -> None:  # type: ignore[no-untyped-def]
    page = BasePage(driver, live_server_url)
    page.open("/")
    page.click(testid)
    page.wait_for_url(expected)


@pytest.mark.ui
def test_register_then_login(driver, live_server_url) -> None:  # type: ignore[no-untyped-def]
    """完整执行注册→登录→跳转控制台，是最小 UI 业务闭环。"""
    email = f"browser-{uuid.uuid4().hex}@example.com"
    RegisterPage(driver, live_server_url).register(email)
    BasePage(driver, live_server_url).wait_for_url("/login")
    LoginPage(driver, live_server_url).login(email)
    BasePage(driver, live_server_url).wait_for_url("/dashboard")


@pytest.mark.ui
@pytest.mark.parametrize("password", ["wrong-password", "Password123", "PASSWORD123!"])
def test_invalid_login_shows_error(driver, live_server_url, password: str) -> None:  # type: ignore[no-untyped-def]
    """错误凭据不能登录，并且页面给出通用错误避免泄露账户信息。"""
    page = LoginPage(driver, live_server_url)
    page.login("missing@example.com", password)
    assert page.visible("login-error")


BANK_PAGES = [
    "/dashboard",
    "/accounts",
    "/deposits",
    "/beneficiaries",
    "/transfers",
    "/transactions",
    "/cards",
    "/payments",
]


@pytest.mark.ui
@pytest.mark.parametrize("path", BANK_PAGES)
def test_protected_pages_redirect_anonymous_user(driver, live_server_url, path: str) -> None:  # type: ignore[no-untyped-def]
    """未登录访问任一银行模块，都应重定向到登录页。"""
    page = BasePage(driver, live_server_url)
    page.open(path)
    page.wait_for_url("/login")


@pytest.mark.ui
@pytest.mark.parametrize("path", BANK_PAGES)
def test_authenticated_user_can_open_bank_pages(ui_user, path: str) -> None:  # type: ignore[no-untyped-def]
    """登录用户可以分别打开八个独立模块，并看到各自页面标题。"""
    _, page = ui_user
    page.open(path)
    assert page.visible("page-title")
