# FinBank · Virtual Bank 全链路自动化测试项目

FinBank 是一个专为软件测试学习和面试演示设计的虚拟银行系统。仓库同时包含被测应用、API/UI/数据库/E2E 自动化框架、Allure 报告和 CI 配置。

> 本项目仅用于测试教学。它不处理真实资金，也不具备生产银行系统所需的合规、风控和安全认证。

## 当前自动化规模

`pytest --collect-only -q` 当前收集 234 条场景：

- 150 条 API 自动化场景
- 66 条 Selenium UI 自动化场景
- 8 条数据库专项校验
- 5 条全链路 E2E 场景
- 5 条金额规则单元测试

参数化用例均对应独立的输入分区、边界或业务状态，不使用空断言凑数量。

## 快速开始

### 本地轻量模式（SQLite）

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
$env:DATABASE_URL="sqlite:///./finbank.db"
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn finbank.main:app --reload
```

打开 <http://127.0.0.1:8000> 或 <http://127.0.0.1:8000/docs>。

### MySQL 容器模式

```bash
copy .env.example .env
docker compose up --build -d
docker compose exec app alembic upgrade head
```

### 执行测试

```bash
pytest -m api --alluredir=artifacts/allure-results
pytest -m db
$env:RUN_UI="true"
pytest -m "ui or e2e"
allure serve artifacts/allure-results
```

接口测试直接发送 HTTP 请求，因此不会弹出浏览器。要观察 Selenium 的真实页面跳转，请执行：

```powershell
$env:RUN_UI="true"
.\.venv\Scripts\python.exe -m pytest tests\ui\test_auth_navigation.py::test_register_then_login --headed --ui-delay=0.8 -v -s
```

- `--headed`：显示真实 Chrome 窗口；
- `--ui-delay=0.8`：每次输入或点击后暂停 0.8 秒，便于学习观察；
- 不加 `--headed`：使用无头 Chrome，适合快速回归和 CI。

### 按银行功能模块执行 UI 测试

Web 端已拆分为概览、账户、存款、收款人、转账、交易明细、卡片和支付八个独立页面。UI 用例与 Page Object 也按相同模块组织，可单独回归：

```powershell
$env:RUN_UI="true"
.\.venv\Scripts\python.exe -m pytest tests\ui\test_accounts_module.py -v
.\.venv\Scripts\python.exe -m pytest tests\ui\test_deposits_module.py -v
.\.venv\Scripts\python.exe -m pytest tests\ui\test_beneficiaries_module.py -v
.\.venv\Scripts\python.exe -m pytest tests\ui\test_transfers_module.py -v
.\.venv\Scripts\python.exe -m pytest tests\ui\test_transactions_module.py -v
.\.venv\Scripts\python.exe -m pytest tests\ui\test_cards_module.py -v
.\.venv\Scripts\python.exe -m pytest tests\ui\test_payments_module.py -v
```

建议先阅读 [`FinBank 自动化测试学习与使用指南`](docs/learning-guide.md)，再查看 [`架构设计`](docs/architecture.md)、[`用例矩阵`](docs/case-matrix.md)、[`测试计划`](docs/test-plan.md) 和 [`面试复盘`](docs/learning-and-interview.md)。
