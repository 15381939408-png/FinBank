# 架构设计说明

## 为什么仓库同时包含被测系统

公开演示银行无法保证接口、数据和环境稳定，也不能访问底层数据库。本仓库自建轻量被测系统，使异常场景、幂等、事务回滚和数据库断言都可重复执行。

```mermaid
flowchart TD
    T["Pytest 用例层"] --> F["业务流层"]
    F --> C["API Clients / Page Objects / DB Assertions"]
    C --> I["Session / WebDriver / SQLAlchemy / Logging"]
    I --> A["FastAPI API 与 Jinja2 页面"]
    A --> S["Application Services"]
    S --> D["SQLAlchemy + MySQL"]
```

四层测试架构让用例只描述业务意图。URL、定位器、Cookie、CSRF 和 SQL 发生变化时，不需要批量修改测试用例。

## 账务设计

`accounts.balance` 用于快速查询，`ledger_entries` 保存不可变的账务依据。存款和转账在同一事务内更新余额并写入流水；转账使用 `SELECT ... FOR UPDATE` 锁定双方账户。这样可以针对部分提交、重复入账和并发覆盖设计高价值测试。

金额使用 Python `Decimal` 和数据库 `DECIMAL(19,4)`。API 使用字符串传输金额，防止 JSON 浮点数引入精度误差。

## 数据库关系

```mermaid
erDiagram
    USERS ||--o{ USER_SESSIONS : owns
    USERS ||--o{ ACCOUNTS : owns
    USERS ||--o{ BENEFICIARIES : configures
    ACCOUNTS ||--o{ DEPOSITS : receives
    ACCOUNTS ||--o{ LEDGER_ENTRIES : records
    ACCOUNTS ||--o{ CARDS : backs
    TRANSFERS ||--|{ LEDGER_ENTRIES : creates
    CARDS ||--o{ PAYMENT_VALIDATIONS : validates
    USERS ||--o{ AUDIT_LOGS : performs
```

## 认证与安全边界

- 浏览器和 Requests 共用服务端 Session Cookie，展示 `requests.Session` 登录态复用。
- Cookie 为 HttpOnly；写接口额外要求 CSRF Token。
- Session、CSRF 和卡号只保存哈希或 Token，接口只返回卡号末四位。
- 日志和 Allure 附件统一脱敏密码、Cookie 和令牌。

