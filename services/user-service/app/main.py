"""REST API user-service: реєстрація за номером телефону з SMS-кодом і видача JWT."""

from __future__ import annotations

import os
import secrets
from collections.abc import Callable
from datetime import UTC, datetime

import jwt
from fastapi import FastAPI, Header, HTTPException, Request, status
from pydantic import BaseModel

from app.domain import (
    CODE_TTL,
    PERMISSIONS,
    CodeExpiredError,
    CodeNotRequestedError,
    InvalidCodeError,
    InvalidPhoneError,
    ResendTooSoonError,
    Role,
    SmsCodeService,
    TooManyAttemptsError,
    UserRepository,
    create_access_token,
    decode_access_token,
    has_permission,
    normalize_phone,
)
from app.observability import setup_observability
from app.readiness import setup_readiness


class InMemorySmsSender:
    """Заглушка SMS-шлюзу: на етапі MVP повідомлення лише накопичуються в пам'яті."""

    def __init__(self) -> None:
        self.outbox: list[tuple[str, str]] = []

    def send(self, phone: str, text: str) -> None:
        self.outbox.append((phone, text))


class CodeRequest(BaseModel):
    phone: str


class CodeRequested(BaseModel):
    phone: str
    expires_in: int


class VerifyRequest(BaseModel):
    phone: str
    code: str
    role: Role = Role.PASSENGER


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - тип токена, не секрет
    role: Role


class UserOut(BaseModel):
    id: int
    phone: str
    role: Role
    permissions: list[str]


def create_app(clock: Callable[[], datetime] | None = None) -> FastAPI:
    app = FastAPI(title="TaxiLive user-service", version="0.1.0")
    setup_readiness(app)
    app.state.clock = clock or (lambda: datetime.now(UTC))
    app.state.codes = SmsCodeService()
    app.state.users = UserRepository()
    app.state.sms = InMemorySmsSender()
    # Секрет підпису береться лише зі змінної оточення; без неї генерується тимчасовий
    app.state.jwt_secret = os.environ.get("JWT_SECRET") or secrets.token_urlsafe(32)
    # Бізнес-метрики (етап 5)
    metrics = setup_observability(app, "user-service")
    codes_sent = metrics.counter("taxilive_auth_codes_sent_total", "Надіслані SMS-коди")
    logins = metrics.counter("taxilive_logins_total", "Успішні входи", ("role",))

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "user-service"}

    @app.post("/auth/request-code", response_model=CodeRequested, status_code=202)
    def request_code(body: CodeRequest, request: Request) -> CodeRequested:
        state = request.app.state
        try:
            phone = normalize_phone(body.phone)
            code = state.codes.issue(phone, state.clock())
        except InvalidPhoneError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
        except ResendTooSoonError as exc:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, str(exc)) from exc
        state.sms.send(phone, f"TaxiLive: ваш код {code}")
        codes_sent.inc()
        return CodeRequested(phone=phone, expires_in=int(CODE_TTL.total_seconds()))

    @app.post("/auth/verify", response_model=TokenResponse)
    def verify(body: VerifyRequest, request: Request) -> TokenResponse:
        state = request.app.state
        try:
            phone = normalize_phone(body.phone)
            state.codes.verify(phone, body.code, state.clock())
        except InvalidPhoneError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
        except (CodeNotRequestedError, CodeExpiredError, InvalidCodeError) as exc:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from exc
        except TooManyAttemptsError as exc:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, str(exc)) from exc
        user = state.users.get_or_create(phone, body.role)
        token = create_access_token(user, state.jwt_secret, state.clock())
        logins.labels(str(user.role)).inc()
        return TokenResponse(access_token=token, role=user.role)

    @app.get("/users/me", response_model=UserOut)
    def me(request: Request, authorization: str = Header(default="")) -> UserOut:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Потрібен Bearer-токен")
        try:
            claims = decode_access_token(token, request.app.state.jwt_secret)
        except jwt.PyJWTError as exc:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Недійсний токен") from exc
        user = request.app.state.users.get_by_id(int(claims["sub"]))
        if user is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Користувача не знайдено")
        all_perms = set().union(*PERMISSIONS.values())
        perms = sorted(p for p in all_perms if has_permission(user.role, p))
        return UserOut(id=user.id, phone=user.phone, role=user.role, permissions=perms)

    return app


app = create_app()
