from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager
from decimal import Decimal

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import select, text

from finbank.api import router as api_router
from finbank.database import Base, SessionLocal, engine
from finbank.errors import AppError, app_error_handler
from finbank.models import FxRate
from finbank.pages import router as page_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

FIXED_RATES = {
    ("CNY", "USD"): Decimal("0.14000000"),
    ("USD", "CNY"): Decimal("7.14285714"),
    ("CNY", "EUR"): Decimal("0.12800000"),
    ("EUR", "CNY"): Decimal("7.81250000"),
    ("USD", "EUR"): Decimal("0.91428571"),
    ("EUR", "USD"): Decimal("1.09375000"),
}


def seed_rates() -> None:
    with SessionLocal() as db:
        for (base, quote), rate in FIXED_RATES.items():
            existing = db.scalar(
                select(FxRate).where(FxRate.base_currency == base, FxRate.quote_currency == quote)
            )
            if not existing:
                db.add(FxRate(base_currency=base, quote_currency=quote, rate=rate))
        db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    seed_rates()
    yield


app = FastAPI(
    title="FinBank Virtual Bank",
    version="0.1.0",
    description="A test-only virtual bank for automation engineering practice.",
    lifespan=lifespan,
)
app.add_exception_handler(AppError, app_error_handler)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "code": "VALIDATION_ERROR",
            "message": "Request validation failed",
            "details": {"errors": jsonable_encoder(exc.errors(), custom_encoder={ValueError: str})},
            "request_id": request.state.request_id,
        },
    )


@app.middleware("http")
async def request_context(request: Request, call_next):  # type: ignore[no-untyped-def]
    request.state.request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
def ready() -> dict[str, str]:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ready"}


app.include_router(api_router)
app.include_router(page_router)
