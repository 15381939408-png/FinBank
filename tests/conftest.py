from __future__ import annotations

import os
import socket
import threading
import time
import uuid
from pathlib import Path

import pytest
import requests

ARTIFACTS = Path("artifacts")
ARTIFACTS.mkdir(exist_ok=True)
worker = os.getenv("PYTEST_XDIST_WORKER", "main")
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = f"sqlite:///./artifacts/finbank-test-{worker}.db"

from fastapi.testclient import TestClient  # noqa: E402

from automation.clients import BankApiClient  # noqa: E402
from automation.flows import BankingFlows  # noqa: E402
from finbank.database import Base, SessionLocal, engine  # noqa: E402
from finbank.main import app, seed_rates  # noqa: E402


@pytest.fixture(autouse=True)
def reset_database():  # type: ignore[no-untyped-def]
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    seed_rates()
    yield


@pytest.fixture
def test_client():  # type: ignore[no-untyped-def]
    with TestClient(app) as client:
        yield client


@pytest.fixture
def bank_client(test_client: TestClient) -> BankApiClient:
    return BankApiClient("", test_client)


@pytest.fixture
def authenticated_client(bank_client: BankApiClient) -> BankApiClient:
    bank_client.register_and_login(f"user-{uuid.uuid4().hex}@example.com")
    return bank_client


@pytest.fixture
def client_factory():  # type: ignore[no-untyped-def]
    live_api_url = os.getenv("LIVE_API_URL")
    if live_api_url:
        return lambda: BankApiClient(live_api_url)
    return lambda: BankApiClient("", TestClient(app))


@pytest.fixture
def flows(client_factory):  # type: ignore[no-untyped-def]
    return BankingFlows(client_factory)


@pytest.fixture
def db():  # type: ignore[no-untyped-def]
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def pytest_addoption(parser):  # type: ignore[no-untyped-def]
    parser.addoption(
        "--headed",
        action="store_true",
        default=False,
        help="Show the real Chrome window while Selenium UI/E2E tests run",
    )
    parser.addoption(
        "--ui-delay",
        action="store",
        type=float,
        default=0.0,
        help="Optional demonstration delay after each browser action (seconds)",
    )


@pytest.fixture(scope="session")
def live_server_url():  # type: ignore[no-untyped-def]
    if os.getenv("RUN_UI", "false").lower() != "true":
        pytest.skip("Set RUN_UI=true to execute Selenium tests")
    remote_browser_url = os.getenv("BROWSER_BASE_URL")
    if remote_browser_url:
        yield remote_browser_url.rstrip("/")
        return
    import uvicorn

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        try:
            if requests.get(f"{url}/health", timeout=0.5).status_code == 200:
                break
        except requests.RequestException:
            time.sleep(0.1)
    else:
        server.should_exit = True
        raise RuntimeError("FinBank live test server did not become ready")
    yield url
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture
def driver(request, live_server_url):  # type: ignore[no-untyped-def]
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options

    options = Options()
    # CI defaults to headless for speed. Learners can pass --headed to watch every action.
    if not request.config.getoption("--headed"):
        options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1440,1200")
    os.environ["UI_ACTION_DELAY"] = str(request.config.getoption("--ui-delay"))
    remote_url = os.getenv("REMOTE_WEBDRIVER_URL")
    browser = (
        webdriver.Remote(command_executor=remote_url, options=options)
        if remote_url
        else webdriver.Chrome(options=options)
    )
    request.node._driver = browser
    if request.config.getoption("--headed"):
        browser.maximize_window()
    yield browser
    browser.quit()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):  # type: ignore[no-untyped-def]
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" or not report.failed:
        return
    browser = getattr(item, "_driver", None)
    if browser is None:
        return
    failure_dir = ARTIFACTS / "ui-failures"
    failure_dir.mkdir(parents=True, exist_ok=True)
    safe_name = item.nodeid.replace("/", "_").replace("::", "_").replace("\\", "_")
    screenshot_path = failure_dir / f"{safe_name}.png"
    html_path = failure_dir / f"{safe_name}.html"
    browser.save_screenshot(str(screenshot_path))
    html_path.write_text(browser.page_source, encoding="utf-8")
    try:
        import allure

        allure.attach.file(str(screenshot_path), "failure-screenshot", allure.attachment_type.PNG)
        allure.attach(browser.page_source, "failure-dom", allure.attachment_type.HTML)
    except ImportError:
        pass
