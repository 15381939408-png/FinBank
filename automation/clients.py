from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from automation.core.api_client import BaseApiClient


class AuthClient(BaseApiClient):
    def register(
        self, email: str, username: str = "Test User", password: str = "Password123!"
    ) -> Any:
        return self.post(
            "/api/v1/auth/register",
            json={"email": email, "username": username, "password": password},
        )

    def login(self, email: str, password: str = "Password123!") -> Any:
        response = self.post("/api/v1/auth/login", json={"email": email, "password": password})
        if response.status_code == 200:
            self.csrf_token = response.json()["data"]["csrf_token"]
        return response

    def register_and_login(self, email: str) -> dict[str, object]:
        register_response = self.register(email)
        assert register_response.status_code == 201
        login_response = self.login(email)
        assert login_response.status_code == 200
        return login_response.json()["data"]


class BankApiClient(AuthClient):
    def create_account(self, currency: str) -> Any:
        return self.post("/api/v1/accounts", json={"currency": currency})

    def accounts(self) -> Any:
        return self.get("/api/v1/accounts")

    def add_beneficiary(self, account_no: str, name: str = "Receiver") -> Any:
        return self.post("/api/v1/beneficiaries", json={"account_no": account_no, "name": name})

    def deposit(self, account_id: int, amount: str | Decimal, key: str | None = None) -> Any:
        return self.post(
            "/api/v1/deposits",
            headers={"Idempotency-Key": key or f"dep-{uuid.uuid4()}"},
            json={"account_id": account_id, "amount": str(amount)},
        )

    def transfer(
        self,
        from_account_id: int,
        to_account_no: str,
        amount: str | Decimal,
        key: str | None = None,
    ) -> Any:
        return self.post(
            "/api/v1/transfers",
            headers={"Idempotency-Key": key or f"trf-{uuid.uuid4()}"},
            json={
                "from_account_id": from_account_id,
                "to_account_no": to_account_no,
                "amount": str(amount),
            },
        )

    def create_card(self, account_id: int, daily_limit: str | Decimal = "1000") -> Any:
        return self.post(
            "/api/v1/cards", json={"account_id": account_id, "daily_limit": str(daily_limit)}
        )

    def validate_payment(
        self, card_id: int, amount: str | Decimal, currency: str, merchant: str = "Demo Store"
    ) -> Any:
        return self.post(
            "/api/v1/payments/validate",
            json={
                "card_id": card_id,
                "amount": str(amount),
                "currency": currency,
                "merchant": merchant,
            },
        )
