# FinBank 自动化测试学习与使用指南

这份文档面向“学过测试理论，但对 Python、Requests、Selenium 和 Pytest 实际组合不熟练”的学习者。建议不要一开始执行全部 234 条用例，而是按模块逐个理解。

## 1. 先区分四种测试

| 类型 | 是否打开浏览器 | 测试对象 | 主要验证内容 | 代码位置 |
|---|---:|---|---|---|
| API 接口测试 | 否 | `/api/v1` HTTP 接口 | 状态码、JSON、权限、边界、幂等 | `tests/api/` |
| UI 页面测试 | 可选 | 用户看到的网页 | 输入、点击、跳转、提示和展示结果 | `tests/ui/` |
| DB 数据库测试 | 否 | SQLAlchemy/数据库记录 | 落库、余额、流水、回滚和关联 | `tests/db/` |
| E2E 全链路测试 | 是 | UI + API + DB | 一条真实业务链路跨层是否一致 | `tests/e2e/` |

接口自动化不会跳转网页，这是正常设计。Requests/TestClient 直接发送 HTTP 请求，速度快、定位问题准确。只有 Selenium UI/E2E 测试会驱动 Chrome；默认隐藏窗口，加 `--headed` 才显示。

## 2. 银行业务模块与作用

| 模块 | 页面 | 业务作用 | UI 测试文件 | API 测试文件 |
|---|---|---|---|---|
| 认证 | `/register`、`/login` | 注册、登录、Session、CSRF、权限 | `test_auth_navigation.py` | `test_auth.py` |
| 账户 | `/accounts` | 每位用户创建 CNY/USD/EUR 账户 | `test_accounts_module.py` | `test_accounts.py` |
| 存款 | `/deposits` | 模拟账户入金，写入余额和贷方流水 | `test_deposits_module.py` | `test_deposits.py` |
| 收款人 | `/beneficiaries` | 保存转账前认可的目标账号 | `test_beneficiaries_module.py` | `test_beneficiaries.py` |
| 转账 | `/transfers` | 同币种转账或按照固定汇率换汇 | `test_transfers_module.py` | `test_transfers.py` |
| 明细 | `/transactions` | 查询账户不可变账务流水 | `test_transactions_module.py` | 账户交易接口用例 |
| 卡片 | `/cards` | 创建、冻结、启用测试借记卡 | `test_cards_module.py` | `test_cards_payments.py` |
| 支付 | `/payments` | 校验卡状态、限额、余额和币种 | `test_payments_module.py` | `test_cards_payments.py` |

## 3. UI 自动化的一次完整调用链

以“创建 CNY 账户”为例：

1. Pytest 收集 `test_accounts_module.py` 中的测试函数。
2. `ui_user` fixture 用 API 快速创建唯一用户，避免每条用例都慢速填写注册页。
3. `driver` fixture 启动 Chrome；`live_server_url` 启动测试专用 FastAPI 服务。
4. `LoginPage.login()` 在真实页面完成登录，浏览器得到 Session Cookie。
5. `AccountsPage.create_account()` 打开 `/accounts`、选择 CNY、点击创建。
6. `BasePage` 使用显式等待寻找 `data-testid` 元素，避免依赖易变化 XPath。
7. 测试最后调用 API 查询账户，用另一层验证 UI 操作确实保存成功。
8. 测试结束后 fixture 关闭浏览器，并重置测试数据库，保证下一条用例独立。

这就是常用的 Arrange / Act / Assert：

- Arrange：准备用户、账户、余额等前置数据。
- Act：通过页面或接口执行被测操作。
- Assert：验证页面、接口响应以及数据库副作用。

## 4. Page Object 为什么不直接写断言

`automation/pages/bank.py` 只封装“页面怎么操作”，例如打开页面、输入金额、点击提交。测试文件负责“预期结果是什么”。这样元素定位变化时只修改 Page Object，业务规则变化时只修改对应测试。

`automation/pages/base.py` 是所有页面的基类，统一提供：

- `open`：打开相对路径；
- `find/click/type`：显式等待后查找、点击、输入；
- `select_text/select_value`：操作下拉框；
- `wait_for_text/wait_for_url`：等待页面结果；
- `screenshot/page_source`：失败证据保存。

## 5. 第一次可视化运行

在 PowerShell 中执行：

```powershell
cd "E:\BaiduNetdiskDownload\codex\FinBank"
$env:RUN_UI="true"
.\.venv\Scripts\python.exe -m pytest tests\ui\test_auth_navigation.py::test_register_then_login --headed --ui-delay=0.8 -v -s
```

你会看到 Chrome 依次打开注册页、填写信息、跳转登录页、再次填写登录信息并进入控制台。`--ui-delay=0.8` 只用于学习演示，不参与元素同步。

再观察开户流程：

```powershell
$env:RUN_UI="true"
.\.venv\Scripts\python.exe -m pytest "tests\ui\test_accounts_module.py::test_create_currency_account_from_ui[CNY]" --headed --ui-delay=0.8 -v -s
```

## 6. 按模块学习的推荐顺序

1. `test_auth_navigation.py`：理解 Selenium、定位器和页面跳转。
2. `test_auth.py`：理解 Requests Session、Cookie、CSRF 和响应断言。
3. `test_accounts_module.py`：理解 fixture、参数化和 UI/API 双重断言。
4. `test_deposits_module.py`：理解 Decimal、幂等与余额变化。
5. `test_beneficiaries_module.py`：理解测试数据准备和用户隔离。
6. `test_transfers_module.py`：理解业务流、汇率、余额不足和事务。
7. `test_database_consistency.py`：理解 SQL 查询和数据库底层断言。
8. `test_bank_journeys.py`：最后理解 UI、API、数据库串联的 E2E。

每学习一个测试，按以下顺序打开代码：测试函数 → Page Object/API Client → fixture → FastAPI route → service → model。不要一开始从所有文件一起看。

## 7. 常用执行命令

```powershell
# API 模块，不会打开浏览器
.\.venv\Scripts\python.exe -m pytest tests\api\test_auth.py -v

# 数据库专项，不会打开浏览器
.\.venv\Scripts\python.exe -m pytest tests\db -v

# UI 模块，显示 Chrome
$env:RUN_UI="true"
.\.venv\Scripts\python.exe -m pytest tests\ui\test_transfers_module.py --headed --ui-delay=0.5 -v -s

# UI 完整回归，隐藏 Chrome，速度更快
$env:RUN_UI="true"
.\.venv\Scripts\python.exe -m pytest tests\ui -v

# E2E 可视化
$env:RUN_UI="true"
.\.venv\Scripts\python.exe -m pytest tests\e2e --headed --ui-delay=0.5 -v -s
```

## 8. 如何阅读失败结果

先看失败用例名称，确定是认证、账户、转账还是其他模块。然后查看：

1. Pytest traceback：失败发生在哪一步；
2. `artifacts/ui-failures/*.png`：失败时浏览器画面；
3. `artifacts/ui-failures/*.html`：失败时完整 DOM；
4. 请求日志中的 URL、状态码和 `request_id`；
5. DB 测试的余额、流水数量和关联断言。

不要看到失败就添加重试或 `sleep`。先判断是定位器、等待条件、测试数据、接口规则还是数据库副作用不符合预期。
