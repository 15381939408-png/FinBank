from __future__ import annotations

import uuid
from dataclasses import dataclass

from automation.clients import BankApiClient


@dataclass
class UserContext:
    client: BankApiClient
    email: str
    accounts: dict[str, dict[str, object]]


class BankingFlows:
    def __init__(self, client_factory):  # type: ignore[no-untyped-def]
        self.client_factory = client_factory

    def onboard(self, currencies: tuple[str, ...] = ("CNY",)) -> UserContext:
        client = self.client_factory()
        email = f"user-{uuid.uuid4().hex[:10]}@example.com"
        client.register_and_login(email)
        accounts = {}
        for currency in currencies:
            response = client.create_account(currency)
            assert response.status_code == 201
            accounts[currency] = response.json()["data"]
        return UserContext(client=client, email=email, accounts=accounts)

    def funded_user(self, currency: str = "CNY", amount: str = "1000") -> UserContext:
        context = self.onboard((currency,))
        account_id = int(context.accounts[currency]["id"])
        assert context.client.deposit(account_id, amount).status_code == 201
        return context

    def connect_beneficiary(
        self, sender: UserContext, receiver: UserContext, currency: str
    ) -> None:
        account_no = str(receiver.accounts[currency]["account_no"])
        assert sender.client.add_beneficiary(account_no).status_code == 201
