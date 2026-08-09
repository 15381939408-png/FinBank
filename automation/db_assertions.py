from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from finbank.models import Account, LedgerEntry, PaymentValidation, Transfer, User


class DatabaseAssertions:
    def __init__(self, db: Session) -> None:
        self.db = db

    def user_is_persisted_securely(self, email: str, plain_password: str) -> User:
        user = self.db.scalar(select(User).where(User.email == email))
        assert user is not None
        assert user.password_hash != plain_password
        assert user.password_hash.startswith("pbkdf2_sha256$")
        return user

    def account_balance_is(self, account_id: int, expected: str | Decimal) -> Account:
        self.db.expire_all()
        account = self.db.get(Account, account_id)
        assert account is not None
        assert account.balance == Decimal(expected)
        return account

    def ledger_count(self, business_type: str, business_id: int) -> int:
        return int(
            self.db.scalar(
                select(func.count())
                .select_from(LedgerEntry)
                .where(
                    LedgerEntry.business_type == business_type,
                    LedgerEntry.business_id == business_id,
                )
            )
            or 0
        )

    def transfer_is_balanced(self, reference: str) -> Transfer:
        transfer = self.db.scalar(select(Transfer).where(Transfer.reference == reference))
        assert transfer is not None
        entries = self.db.scalars(
            select(LedgerEntry).where(
                LedgerEntry.business_type == "TRANSFER", LedgerEntry.business_id == transfer.id
            )
        ).all()
        assert len(entries) == 2
        assert {entry.direction for entry in entries} == {"DEBIT", "CREDIT"}
        return transfer

    def payment_recorded(self, validation_id: int, result: str) -> PaymentValidation:
        row = self.db.get(PaymentValidation, validation_id)
        assert row is not None
        assert row.result == result
        return row
