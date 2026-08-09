from __future__ import annotations

import secrets
import uuid
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from finbank.config import get_settings
from finbank.errors import AppError
from finbank.models import (
    Account,
    AuditLog,
    Beneficiary,
    Card,
    Deposit,
    FxRate,
    LedgerEntry,
    PaymentValidation,
    Transfer,
    User,
    UserSession,
)
from finbank.security import hash_password, new_token, token_hash, verify_password

MONEY = Decimal("0.0001")


def money(value: Decimal) -> Decimal:
    return value.quantize(MONEY, rounding=ROUND_HALF_UP)


def serialize_money(value: Decimal) -> str:
    return f"{money(value):.4f}"


def audit(db: Session, user_id: int | None, action: str, resource: str, request_id: str) -> None:
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            resource=resource,
            request_id=request_id,
            result="SUCCESS",
        )
    )


def register(db: Session, email: str, username: str, password: str) -> User:
    email = email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise AppError("EMAIL_EXISTS", "Email is already registered", 409)
    user = User(email=email, username=username.strip(), password_hash=hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def login(db: Session, email: str, password: str) -> tuple[User, str, str]:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if not user or not verify_password(password, user.password_hash):
        raise AppError("INVALID_CREDENTIALS", "Email or password is incorrect", 401)
    raw_session, raw_csrf = new_token(), new_token()
    db.add(
        UserSession(
            token_hash=token_hash(raw_session),
            csrf_hash=token_hash(raw_csrf),
            user_id=user.id,
            expires_at=datetime.now(UTC).replace(tzinfo=None)
            + timedelta(minutes=get_settings().session_ttl_minutes),
        )
    )
    db.commit()
    return user, raw_session, raw_csrf


def account_dict(account: Account) -> dict[str, object]:
    return {
        "id": account.id,
        "account_no": account.account_no,
        "currency": account.currency,
        "balance": serialize_money(account.balance),
        "status": account.status,
        "version": account.version,
    }


def create_account(db: Session, user: User, currency: str) -> Account:
    account = Account(
        account_no=f"88{secrets.randbelow(10**14):014d}", user_id=user.id, currency=currency
    )
    db.add(account)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            "ACCOUNT_EXISTS", "An account already exists for this currency", 409
        ) from exc
    db.refresh(account)
    return account


def owned_account(db: Session, user: User, account_id: int, lock: bool = False) -> Account:
    query = select(Account).where(Account.id == account_id, Account.user_id == user.id)
    if lock:
        query = query.with_for_update()
    account = db.scalar(query)
    if not account:
        raise AppError("ACCOUNT_NOT_FOUND", "Account was not found", 404)
    if account.status != "ACTIVE":
        raise AppError("ACCOUNT_INACTIVE", "Account is not active", 409)
    return account


def get_rate(db: Session, base: str, quote: str) -> Decimal:
    if base == quote:
        return Decimal("1")
    rate = db.scalar(
        select(FxRate.rate).where(FxRate.base_currency == base, FxRate.quote_currency == quote)
    )
    if rate is None:
        raise AppError("FX_RATE_NOT_FOUND", "Exchange rate is unavailable", 422)
    return Decimal(rate)


def create_deposit(
    db: Session, user: User, account_id: int, amount: Decimal, idempotency_key: str
) -> Deposit:
    existing = db.scalar(select(Deposit).where(Deposit.idempotency_key == idempotency_key))
    if existing:
        owned_account(db, user, existing.account_id)
        if existing.account_id != account_id or existing.amount != money(amount):
            raise AppError(
                "IDEMPOTENCY_CONFLICT",
                "Idempotency key was already used with a different request",
                409,
            )
        return existing
    account = owned_account(db, user, account_id, lock=True)
    amount = money(amount)
    account.balance = money(account.balance + amount)
    account.version += 1
    deposit = Deposit(
        reference=str(uuid.uuid4()),
        account_id=account.id,
        amount=amount,
        idempotency_key=idempotency_key,
    )
    db.add(deposit)
    db.flush()
    db.add(
        LedgerEntry(
            business_type="DEPOSIT",
            business_id=deposit.id,
            account_id=account.id,
            direction="CREDIT",
            amount=amount,
            currency=account.currency,
            balance_after=account.balance,
        )
    )
    db.commit()
    db.refresh(deposit)
    return deposit


def create_transfer(
    db: Session,
    user: User,
    from_account_id: int,
    to_account_no: str,
    amount: Decimal,
    idempotency_key: str,
) -> Transfer:
    existing = db.scalar(select(Transfer).where(Transfer.idempotency_key == idempotency_key))
    if existing:
        owned_account(db, user, existing.from_account_id)
        existing_target = db.get(Account, existing.to_account_id)
        if (
            existing.from_account_id != from_account_id
            or existing_target.account_no != to_account_no
            or existing.source_amount != money(amount)
        ):
            raise AppError(
                "IDEMPOTENCY_CONFLICT",
                "Idempotency key was already used with a different request",
                409,
            )
        return existing
    source = owned_account(db, user, from_account_id, lock=True)
    target = db.scalar(select(Account).where(Account.account_no == to_account_no).with_for_update())
    if not target:
        raise AppError("TARGET_NOT_FOUND", "Target account was not found", 404)
    if target.id == source.id:
        raise AppError("SAME_ACCOUNT", "Source and target accounts must differ", 422)
    if target.status != "ACTIVE":
        raise AppError("TARGET_INACTIVE", "Target account is not active", 409)
    beneficiary = db.scalar(
        select(Beneficiary).where(
            Beneficiary.user_id == user.id,
            Beneficiary.account_no == to_account_no,
            Beneficiary.status == "ACTIVE",
        )
    )
    if not beneficiary:
        raise AppError("BENEFICIARY_REQUIRED", "Target must be an active beneficiary", 403)
    amount = money(amount)
    if source.balance < amount:
        raise AppError("INSUFFICIENT_FUNDS", "Account balance is insufficient", 409)
    rate = get_rate(db, source.currency, target.currency)
    target_amount = money(amount * rate)
    source.balance = money(source.balance - amount)
    target.balance = money(target.balance + target_amount)
    source.version += 1
    target.version += 1
    transfer = Transfer(
        reference=str(uuid.uuid4()),
        from_account_id=source.id,
        to_account_id=target.id,
        source_amount=amount,
        target_amount=target_amount,
        exchange_rate=rate,
        idempotency_key=idempotency_key,
    )
    db.add(transfer)
    db.flush()
    db.add_all(
        [
            LedgerEntry(
                business_type="TRANSFER",
                business_id=transfer.id,
                account_id=source.id,
                direction="DEBIT",
                amount=amount,
                currency=source.currency,
                balance_after=source.balance,
            ),
            LedgerEntry(
                business_type="TRANSFER",
                business_id=transfer.id,
                account_id=target.id,
                direction="CREDIT",
                amount=target_amount,
                currency=target.currency,
                balance_after=target.balance,
            ),
        ]
    )
    db.commit()
    db.refresh(transfer)
    return transfer


def create_card(db: Session, user: User, account_id: int, daily_limit: Decimal) -> Card:
    account = owned_account(db, user, account_id)
    token = secrets.token_hex(24)
    card = Card(
        user_id=user.id,
        account_id=account.id,
        card_token=token_hash(token),
        last_four=f"{secrets.randbelow(10000):04d}",
        daily_limit=money(daily_limit),
    )
    db.add(card)
    db.commit()
    db.refresh(card)
    return card


def validate_payment(
    db: Session, user: User, card_id: int, merchant: str, amount: Decimal, currency: str
) -> PaymentValidation:
    card = db.scalar(select(Card).where(Card.id == card_id, Card.user_id == user.id))
    if not card:
        raise AppError("CARD_NOT_FOUND", "Card was not found", 404)
    amount = money(amount)
    account = db.get(Account, card.account_id)
    reason: str | None = None
    if card.status != "ACTIVE":
        reason = "CARD_INACTIVE"
    elif currency != account.currency:
        reason = "CURRENCY_MISMATCH"
    elif amount > card.daily_limit:
        reason = "DAILY_LIMIT_EXCEEDED"
    elif amount > account.balance:
        reason = "INSUFFICIENT_FUNDS"
    validation = PaymentValidation(
        card_id=card.id,
        merchant=merchant,
        amount=amount,
        currency=currency,
        result="DECLINED" if reason else "APPROVED",
        reason=reason,
    )
    db.add(validation)
    db.commit()
    db.refresh(validation)
    return validation
