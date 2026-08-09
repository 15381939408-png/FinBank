from __future__ import annotations

from automation.pages.base import BasePage


class LoginPage(BasePage):
    """登录页对象：只封装登录页面上的输入和点击，不写业务断言。"""

    def login(self, email: str, password: str = "Password123!") -> None:
        """打开登录页，输入凭据并提交；跳转结果由测试用例断言。"""
        self.open("/login")
        self.type("email-input", email)
        self.type("password-input", password)
        self.click("login-submit")


class RegisterPage(BasePage):
    """注册页对象：集中维护注册表单的稳定 data-testid 定位。"""

    def register(
        self, email: str, username: str = "UI User", password: str = "Password123!"
    ) -> None:
        self.open("/register")
        self.type("register-email", email)
        self.type("register-username", username)
        self.type("register-password", password)
        self.click("register-submit")


class AccountsPage(BasePage):
    """账户模块：负责 CNY、USD、EUR 多币种账户的页面操作。"""

    def create_account(self, currency: str) -> None:
        """进入账户页，选择币种并等待开户成功提示。"""
        self.open("/accounts")
        self.select_text("currency-select", currency)
        self.click("create-account")
        self.wait_for_text("toast", "操作成功")


class DepositPage(BasePage):
    """存款模块：向当前用户的指定账户模拟入金。"""

    def deposit(self, amount: str) -> None:
        """进入存款页并提交金额；账户由页面默认选择第一个可用账户。"""
        self.open("/deposits")
        self.type("deposit-amount", amount)
        self.click("deposit-submit")
        self.wait_for_text("toast", "操作成功")


class BeneficiariesPage(BasePage):
    """收款人模块：维护转账前所需的可信收款账号。"""

    def add_beneficiary(self, name: str, account_no: str) -> None:
        self.open("/beneficiaries")
        self.type("beneficiary-name", name)
        self.type("beneficiary-account", account_no)
        self.click("beneficiary-submit")
        self.wait_for_text("toast", "操作成功")


class TransferPage(BasePage):
    """转账模块：封装同币种和跨币种共用的转账表单。"""

    def transfer(self, account_no: str, amount: str) -> None:
        self.open("/transfers")
        self.type("transfer-target", account_no)
        self.type("transfer-amount", amount)
        self.click("transfer-submit")
        self.wait_for_text("toast", "操作成功")


class CardsPage(BasePage):
    """卡片模块：创建绑定到账户的测试借记卡。"""

    def create_card(self, limit: str) -> None:
        self.open("/cards")
        self.type("card-limit", limit)
        self.click("card-submit")
        self.wait_for_text("toast", "操作成功")


class PaymentsPage(BasePage):
    """支付模块：提交支付授权校验，不产生真实扣款。"""

    def validate_payment(self, amount: str) -> None:
        self.open("/payments")
        self.type("payment-amount", amount)
        self.click("payment-submit")
        self.wait_for_text("toast", "操作成功")


class TransactionsPage(BasePage):
    """交易明细模块：展示账户对应的不可变账务流水。"""

    def open_transactions(self) -> None:
        self.open("/transactions")
        self.find("transaction-list")


class DashboardPage(BasePage):
    """E2E 业务门面：组合多个独立页面，让全链路用例保持易读。"""

    def create_account(self, currency: str) -> None:
        AccountsPage(self.driver, self.base_url).create_account(currency)

    def deposit(self, amount: str) -> None:
        DepositPage(self.driver, self.base_url).deposit(amount)

    def add_beneficiary(self, name: str, account_no: str) -> None:
        BeneficiariesPage(self.driver, self.base_url).add_beneficiary(name, account_no)

    def transfer(self, account_no: str, amount: str) -> None:
        TransferPage(self.driver, self.base_url).transfer(account_no, amount)
