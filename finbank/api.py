from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from finbank.config import get_settings
from finbank.database import get_db
from finbank.dependencies import get_current_session, get_current_user, require_csrf
from finbank.errors import AppError
from finbank.models import (
    Account,
    Beneficiary,
    Card,
    Deposit,
    FxRate,
    LedgerEntry,
    Transfer,
    User,
    UserSession,
)
from finbank.schemas import (
    AccountCreate,
    BeneficiaryCreate,
    CardCreate,
    CardStatusUpdate,
    DepositCreate,
    FxQuoteRequest,
    LoginRequest,
    PaymentRequest,
    RegisterRequest,
    TransferCreate,
)
from finbank.services import (
    account_dict,
    audit,
    create_account,
    create_card,
    create_deposit,
    create_transfer,
    get_rate,
    login,
    money,
    owned_account,
    register,
    serialize_money,
    validate_payment,
)

router = APIRouter(prefix="/api/v1")


def ok(request: Request, data: object) -> dict[str, object]:
    return {"data": data, "request_id": request.state.request_id}


def record_audit(
    db: Session, user_id: int | None, action: str, resource: str, request: Request
) -> None:
    audit(db, user_id, action, resource, request.state.request_id)
    db.commit()


@router.post("/auth/register", status_code=201)
def register_user(
    payload: RegisterRequest, request: Request, db: Session = Depends(get_db)
) -> dict[str, object]:
    user = register(db, str(payload.email), payload.username, payload.password)
    record_audit(db, user.id, "USER_REGISTERED", f"user:{user.id}", request)
    return ok(
        request,
        {"id": user.id, "email": user.email, "username": user.username, "status": user.status},
    )


@router.post("/auth/login")
def login_user(
    payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)
) -> dict[str, object]:
    user, raw_session, csrf = login(db, str(payload.email), payload.password)
    record_audit(db, user.id, "USER_LOGGED_IN", f"user:{user.id}", request)
    response.set_cookie(
        "finbank_session",
        raw_session,
        httponly=True,
        secure=get_settings().cookie_secure,
        samesite="lax",
        max_age=get_settings().session_ttl_minutes * 60,
    )
    return ok(
        request,
        {
            "user": {"id": user.id, "email": user.email, "username": user.username},
            "csrf_token": csrf,
        },
    )


@router.post("/auth/logout", dependencies=[Depends(require_csrf)])
def logout_user(
    request: Request,
    response: Response,
    current_session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    record_audit(
        db, current_session.user_id, "USER_LOGGED_OUT", f"user:{current_session.user_id}", request
    )
    db.delete(current_session)
    db.commit()
    response.delete_cookie("finbank_session")
    return ok(request, {"logged_out": True})


@router.get("/auth/me")
def auth_me(request: Request, user: User = Depends(get_current_user)) -> dict[str, object]:
    return ok(
        request,
        {"id": user.id, "email": user.email, "username": user.username, "status": user.status},
    )


@router.get("/accounts")
def list_accounts(
    request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, object]:
    accounts = db.scalars(
        select(Account).where(Account.user_id == user.id).order_by(Account.id)
    ).all()
    return ok(request, [account_dict(account) for account in accounts])


@router.post("/accounts", status_code=201, dependencies=[Depends(require_csrf)])
def add_account(
    payload: AccountCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    account = create_account(db, user, payload.currency)
    record_audit(db, user.id, "ACCOUNT_CREATED", f"account:{account.id}", request)
    return ok(request, account_dict(account))


@router.get("/accounts/{account_id}")
def get_account(
    account_id: int,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    return ok(request, account_dict(owned_account(db, user, account_id)))


@router.get("/accounts/{account_id}/transactions")
def account_transactions(
    account_id: int,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    account = owned_account(db, user, account_id)
    entries = db.scalars(
        select(LedgerEntry)
        .where(LedgerEntry.account_id == account.id)
        .order_by(LedgerEntry.id.desc())
    ).all()
    return ok(
        request,
        [
            {
                "id": entry.id,
                "business_type": entry.business_type,
                "business_id": entry.business_id,
                "direction": entry.direction,
                "amount": serialize_money(entry.amount),
                "currency": entry.currency,
                "balance_after": serialize_money(entry.balance_after),
            }
            for entry in entries
        ],
    )


@router.get("/beneficiaries")
def list_beneficiaries(
    request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, object]:
    rows = db.scalars(
        select(Beneficiary).where(Beneficiary.user_id == user.id).order_by(Beneficiary.id)
    ).all()
    return ok(
        request,
        [
            {"id": row.id, "account_no": row.account_no, "name": row.name, "status": row.status}
            for row in rows
        ],
    )


@router.post("/beneficiaries", status_code=201, dependencies=[Depends(require_csrf)])
def add_beneficiary(
    payload: BeneficiaryCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    target = db.scalar(select(Account).where(Account.account_no == payload.account_no))
    if not target:
        raise AppError("TARGET_NOT_FOUND", "Target account was not found", 404)
    if target.user_id == user.id:
        raise AppError("OWN_ACCOUNT", "Own account cannot be added as a beneficiary", 422)
    if db.scalar(
        select(Beneficiary).where(
            Beneficiary.user_id == user.id, Beneficiary.account_no == payload.account_no
        )
    ):
        raise AppError("BENEFICIARY_EXISTS", "Beneficiary already exists", 409)
    row = Beneficiary(user_id=user.id, account_no=payload.account_no, name=payload.name.strip())
    db.add(row)
    db.commit()
    db.refresh(row)
    record_audit(db, user.id, "BENEFICIARY_CREATED", f"beneficiary:{row.id}", request)
    return ok(
        request,
        {"id": row.id, "account_no": row.account_no, "name": row.name, "status": row.status},
    )


@router.delete("/beneficiaries/{beneficiary_id}", dependencies=[Depends(require_csrf)])
def remove_beneficiary(
    beneficiary_id: int,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    row = db.scalar(
        select(Beneficiary).where(Beneficiary.id == beneficiary_id, Beneficiary.user_id == user.id)
    )
    if not row:
        raise AppError("BENEFICIARY_NOT_FOUND", "Beneficiary was not found", 404)
    db.delete(row)
    db.commit()
    record_audit(db, user.id, "BENEFICIARY_DELETED", f"beneficiary:{beneficiary_id}", request)
    return ok(request, {"deleted": True})


@router.get("/fx/rates")
def list_rates(
    request: Request, _: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, object]:
    rows = db.scalars(select(FxRate).order_by(FxRate.base_currency, FxRate.quote_currency)).all()
    return ok(
        request,
        [
            {
                "base_currency": row.base_currency,
                "quote_currency": row.quote_currency,
                "rate": str(row.rate),
            }
            for row in rows
        ],
    )


@router.post("/fx/quote", dependencies=[Depends(require_csrf)])
def quote_fx(
    payload: FxQuoteRequest,
    request: Request,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    rate = get_rate(db, payload.base_currency, payload.quote_currency)
    return ok(
        request,
        {
            "base_currency": payload.base_currency,
            "quote_currency": payload.quote_currency,
            "source_amount": serialize_money(payload.amount),
            "target_amount": serialize_money(money(payload.amount * rate)),
            "rate": str(rate),
        },
    )


@router.post("/deposits", status_code=201, dependencies=[Depends(require_csrf)])
def add_deposit(
    payload: DepositCreate,
    request: Request,
    idempotency_key: str = Header(min_length=8, max_length=80, alias="Idempotency-Key"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    row = create_deposit(db, user, payload.account_id, payload.amount, idempotency_key)
    record_audit(db, user.id, "DEPOSIT_COMPLETED", f"deposit:{row.id}", request)
    return ok(
        request,
        {
            "reference": row.reference,
            "account_id": row.account_id,
            "amount": serialize_money(row.amount),
            "status": row.status,
        },
    )


@router.get("/deposits/{reference}")
def get_deposit(
    reference: str,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    row = db.scalar(select(Deposit).where(Deposit.reference == reference))
    if not row:
        raise AppError("DEPOSIT_NOT_FOUND", "Deposit was not found", 404)
    owned_account(db, user, row.account_id)
    return ok(
        request,
        {
            "reference": row.reference,
            "account_id": row.account_id,
            "amount": serialize_money(row.amount),
            "status": row.status,
        },
    )


@router.post("/transfers/quote", dependencies=[Depends(require_csrf)])
def quote_transfer(
    payload: TransferCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    source = owned_account(db, user, payload.from_account_id)
    target = db.scalar(select(Account).where(Account.account_no == payload.to_account_no))
    if not target:
        raise AppError("TARGET_NOT_FOUND", "Target account was not found", 404)
    rate = get_rate(db, source.currency, target.currency)
    return ok(
        request,
        {
            "source_amount": serialize_money(payload.amount),
            "target_amount": serialize_money(money(payload.amount * rate)),
            "rate": str(rate),
            "source_currency": source.currency,
            "target_currency": target.currency,
        },
    )


@router.post("/transfers", status_code=201, dependencies=[Depends(require_csrf)])
def add_transfer(
    payload: TransferCreate,
    request: Request,
    idempotency_key: str = Header(min_length=8, max_length=80, alias="Idempotency-Key"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    row = create_transfer(
        db, user, payload.from_account_id, payload.to_account_no, payload.amount, idempotency_key
    )
    record_audit(db, user.id, "TRANSFER_COMPLETED", f"transfer:{row.id}", request)
    return ok(request, transfer_dict(row))


def transfer_dict(row: Transfer) -> dict[str, object]:
    return {
        "reference": row.reference,
        "from_account_id": row.from_account_id,
        "to_account_id": row.to_account_id,
        "source_amount": serialize_money(row.source_amount),
        "target_amount": serialize_money(row.target_amount),
        "exchange_rate": str(row.exchange_rate),
        "status": row.status,
    }


@router.get("/transfers/{reference}")
def get_transfer(
    reference: str,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    row = db.scalar(select(Transfer).where(Transfer.reference == reference))
    if not row:
        raise AppError("TRANSFER_NOT_FOUND", "Transfer was not found", 404)
    owned_account(db, user, row.from_account_id)
    return ok(request, transfer_dict(row))


@router.get("/cards")
def list_cards(
    request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict[str, object]:
    rows = db.scalars(select(Card).where(Card.user_id == user.id).order_by(Card.id)).all()
    return ok(request, [card_dict(row) for row in rows])


def card_dict(row: Card) -> dict[str, object]:
    return {
        "id": row.id,
        "account_id": row.account_id,
        "last_four": row.last_four,
        "status": row.status,
        "daily_limit": serialize_money(row.daily_limit),
    }


@router.post("/cards", status_code=201, dependencies=[Depends(require_csrf)])
def add_card(
    payload: CardCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    card = create_card(db, user, payload.account_id, payload.daily_limit)
    record_audit(db, user.id, "CARD_CREATED", f"card:{card.id}", request)
    return ok(request, card_dict(card))


@router.patch("/cards/{card_id}/status", dependencies=[Depends(require_csrf)])
def update_card_status(
    card_id: int,
    payload: CardStatusUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    row = db.scalar(select(Card).where(Card.id == card_id, Card.user_id == user.id))
    if not row:
        raise AppError("CARD_NOT_FOUND", "Card was not found", 404)
    row.status = payload.status
    db.commit()
    db.refresh(row)
    record_audit(db, user.id, "CARD_STATUS_UPDATED", f"card:{row.id}", request)
    return ok(request, card_dict(row))


@router.post("/payments/validate", dependencies=[Depends(require_csrf)])
def payment_validate(
    payload: PaymentRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    row = validate_payment(
        db, user, payload.card_id, payload.merchant, payload.amount, payload.currency
    )
    record_audit(db, user.id, "PAYMENT_VALIDATED", f"payment:{row.id}", request)
    return ok(
        request,
        {
            "id": row.id,
            "result": row.result,
            "reason": row.reason,
            "amount": serialize_money(row.amount),
            "currency": row.currency,
        },
    )
