from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, EmailStr, Field, field_validator

CURRENCIES = {"CNY", "USD", "EUR"}


class RegisterRequest(BaseModel):
    email: EmailStr
    username: str = Field(min_length=2, max_length=50)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AccountCreate(BaseModel):
    currency: str

    @field_validator("currency")
    @classmethod
    def valid_currency(cls, value: str) -> str:
        value = value.upper()
        if value not in CURRENCIES:
            raise ValueError("currency must be CNY, USD or EUR")
        return value


class BeneficiaryCreate(BaseModel):
    account_no: str = Field(min_length=10, max_length=20)
    name: str = Field(min_length=2, max_length=80)


class MoneyRequest(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=19, decimal_places=4)


class DepositCreate(MoneyRequest):
    account_id: int


class FxQuoteRequest(MoneyRequest):
    base_currency: str
    quote_currency: str

    @field_validator("base_currency", "quote_currency")
    @classmethod
    def valid_currency(cls, value: str) -> str:
        value = value.upper()
        if value not in CURRENCIES:
            raise ValueError("unsupported currency")
        return value


class TransferCreate(MoneyRequest):
    from_account_id: int
    to_account_no: str


class CardCreate(BaseModel):
    account_id: int
    daily_limit: Decimal = Field(gt=0, max_digits=19, decimal_places=4)


class CardStatusUpdate(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def valid_status(cls, value: str) -> str:
        value = value.upper()
        if value not in {"ACTIVE", "FROZEN"}:
            raise ValueError("status must be ACTIVE or FROZEN")
        return value


class PaymentRequest(MoneyRequest):
    card_id: int
    merchant: str = Field(min_length=2, max_length=100)
    currency: str

    @field_validator("currency")
    @classmethod
    def valid_payment_currency(cls, value: str) -> str:
        value = value.upper()
        if value not in CURRENCIES:
            raise ValueError("unsupported currency")
        return value
