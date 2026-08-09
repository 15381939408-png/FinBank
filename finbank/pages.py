from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from finbank.config import get_settings
from finbank.database import get_db
from finbank.errors import AppError
from finbank.services import login, register

router = APIRouter()
templates = Jinja2Templates(directory="finbank/templates")


@router.get("/", response_class=HTMLResponse)
def home(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request=request, name="index.html")


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, error: str | None = None) -> HTMLResponse:
    return templates.TemplateResponse(request=request, name="login.html", context={"error": error})


@router.post("/login")
def login_form(
    request: Request,
    email: str = Form(),
    password: str = Form(),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    try:
        _, raw_session, csrf = login(db, email, password)
    except AppError:
        return RedirectResponse("/login?error=Invalid+email+or+password", status_code=303)
    response = RedirectResponse("/dashboard", status_code=303)
    response.set_cookie(
        "finbank_session",
        raw_session,
        httponly=True,
        samesite="lax",
        secure=get_settings().cookie_secure,
    )
    response.set_cookie(
        "finbank_csrf",
        csrf,
        httponly=False,
        samesite="lax",
        secure=get_settings().cookie_secure,
    )
    return response


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request, error: str | None = None) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request, name="register.html", context={"error": error}
    )


@router.post("/register")
def register_form(
    email: str = Form(),
    username: str = Form(),
    password: str = Form(),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    try:
        register(db, email, username, password)
    except AppError as exc:
        return RedirectResponse(f"/register?error={exc.code}", status_code=303)
    return RedirectResponse("/login", status_code=303)


def render_bank_page(request: Request, template_name: str, active_page: str) -> HTMLResponse:
    if not request.cookies.get("finbank_session"):
        return RedirectResponse("/login", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name=template_name,
        context={"active_page": active_page},
    )


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard_page(request: Request) -> HTMLResponse:
    return render_bank_page(request, "dashboard.html", "dashboard")


@router.get("/accounts", response_class=HTMLResponse)
def accounts_page(request: Request) -> HTMLResponse:
    return render_bank_page(request, "accounts.html", "accounts")


@router.get("/deposits", response_class=HTMLResponse)
def deposits_page(request: Request) -> HTMLResponse:
    return render_bank_page(request, "deposits.html", "deposits")


@router.get("/beneficiaries", response_class=HTMLResponse)
def beneficiaries_page(request: Request) -> HTMLResponse:
    return render_bank_page(request, "beneficiaries.html", "beneficiaries")


@router.get("/transfers", response_class=HTMLResponse)
def transfers_page(request: Request) -> HTMLResponse:
    return render_bank_page(request, "transfers.html", "transfers")


@router.get("/transactions", response_class=HTMLResponse)
def transactions_page(request: Request) -> HTMLResponse:
    return render_bank_page(request, "transactions.html", "transactions")


@router.get("/cards", response_class=HTMLResponse)
def cards_page(request: Request) -> HTMLResponse:
    return render_bank_page(request, "cards.html", "cards")


@router.get("/payments", response_class=HTMLResponse)
def payments_page(request: Request) -> HTMLResponse:
    return render_bank_page(request, "payments.html", "payments")
