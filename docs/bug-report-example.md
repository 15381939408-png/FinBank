# 缺陷报告示例

## [FB-001] 重复幂等键导致存款重复入账（示例）

- 严重程度：Critical
- 模块：Deposit / Ledger
- 前置条件：CNY 账户余额为 0
- 步骤：使用相同 `Idempotency-Key` 连续发送两次金额 100 的存款请求
- 预期：返回同一业务编号；余额为 100；存款和流水各一条
- 实际（示例）：余额为 200；生成两条流水
- 数据库证据：附 `deposits`、`accounts`、`ledger_entries` 查询结果
- 自动化覆盖：`test_deposit_is_idempotent`、`test_07_idempotency_does_not_duplicate_rows`

该文档展示缺陷表达格式，不表示当前代码仍存在该缺陷。

