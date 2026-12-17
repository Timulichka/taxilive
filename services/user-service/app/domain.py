"""Бізнес-логіка user-service: номери телефонів, SMS-коди, ролі та JWT (FR-1, FR-2, NFR-4)."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import StrEnum

import jwt

CODE_LENGTH = 6
CODE_TTL = timedelta(minutes=5)
RESEND_COOLDOWN = timedelta(seconds=60)
MAX_ATTEMPTS = 3
ACCESS_TOKEN_TTL = timedelta(minutes=15)
JWT_ALGORITHM = "HS256"

_UA_PHONE = re.compile(r"^\+380\d{9}$")


class Role(StrEnum):
    PASSENGER = "passenger"
    DRIVER = "driver"
    DISPATCHER = "dispatcher"
    ADMIN = "admin"


# Матриця прав доступу ролей (FR-2)
PERMISSIONS: dict[Role, frozenset[str]] = {
    Role.PASSENGER: frozenset({"ride:create", "ride:cancel", "ride:rate", "profile:edit"}),
    Role.DRIVER: frozenset(
        {"ride:accept", "ride:update_status", "ride:rate", "location:publish", "profile:edit"}
    ),
    Role.DISPATCHER: frozenset({"ride:view_all", "ride:assign_manual", "ride:cancel"}),
    Role.ADMIN: frozenset(
        {"ride:view_all", "ride:assign_manual", "ride:cancel", "tariff:manage", "driver:manage"}
    ),
}


def has_permission(role: Role, permission: str) -> bool:
    return permission in PERMISSIONS[role]


class AuthError(Exception):
    """Базова помилка автентифікації."""


class InvalidPhoneError(AuthError):
    pass


class CodeNotRequestedError(AuthError):
    pass


class CodeExpiredError(AuthError):
    pass


class TooManyAttemptsError(AuthError):
    pass


class InvalidCodeError(AuthError):
    pass


class ResendTooSoonError(AuthError):
    pass


def normalize_phone(raw: str) -> str:
    """Приводить український номер до формату E.164 (+380XXXXXXXXX)."""
    digits = re.sub(r"[\s\-()]", "", raw)
    if digits.startswith("+"):
        candidate = digits
    elif digits.startswith("380"):
        candidate = "+" + digits
    elif digits.startswith("0") and len(digits) == 10:
        candidate = "+38" + digits
    else:
        candidate = digits
    if not _UA_PHONE.match(candidate):
        raise InvalidPhoneError(f"Некоректний номер телефону: {raw!r}")
    return candidate


def _hash_code(code: str) -> str:
    # Код зберігається лише у вигляді хешу, щоб не потрапити в логи чи дампи пам'яті
    return hashlib.sha256(code.encode()).hexdigest()


@dataclass
class _PendingCode:
    code_hash: str
    issued_at: datetime
    attempts_left: int = MAX_ATTEMPTS


@dataclass
class SmsCodeService:
    """Видає та перевіряє одноразові SMS-коди (FR-1)."""

    _pending: dict[str, _PendingCode] = field(default_factory=dict)

    def issue(self, phone: str, now: datetime) -> str:
        current = self._pending.get(phone)
        if current and now - current.issued_at < RESEND_COOLDOWN:
            raise ResendTooSoonError("Повторний код можна запросити через 60 с")
        code = f"{secrets.randbelow(10**CODE_LENGTH):0{CODE_LENGTH}d}"
        self._pending[phone] = _PendingCode(code_hash=_hash_code(code), issued_at=now)
        return code

    def verify(self, phone: str, code: str, now: datetime) -> None:
        pending = self._pending.get(phone)
        if pending is None:
            raise CodeNotRequestedError("Код для цього номера не запитувався")
        if now - pending.issued_at > CODE_TTL:
            del self._pending[phone]
            raise CodeExpiredError("Термін дії коду минув")
        if pending.attempts_left <= 0:
            raise TooManyAttemptsError("Вичерпано кількість спроб")
        if not hmac.compare_digest(pending.code_hash, _hash_code(code)):
            pending.attempts_left -= 1
            if pending.attempts_left <= 0:
                del self._pending[phone]
                raise TooManyAttemptsError("Вичерпано кількість спроб")
            raise InvalidCodeError(f"Невірний код, залишилось спроб: {pending.attempts_left}")
        del self._pending[phone]


@dataclass(frozen=True)
class User:
    id: int
    phone: str
    role: Role


@dataclass
class UserRepository:
    """Сховище користувачів у пам'яті (на етапі 2+ замінюється на PostgreSQL)."""

    _by_phone: dict[str, User] = field(default_factory=dict)

    def get_or_create(self, phone: str, role: Role) -> User:
        user = self._by_phone.get(phone)
        if user is None:
            user = User(id=len(self._by_phone) + 1, phone=phone, role=role)
            self._by_phone[phone] = user
        return user

    def get_by_id(self, user_id: int) -> User | None:
        return next((u for u in self._by_phone.values() if u.id == user_id), None)


def create_access_token(user: User, secret: str, now: datetime | None = None) -> str:
    issued = now or datetime.now(UTC)
    payload = {
        "sub": str(user.id),
        "role": user.role.value,
        "iat": issued,
        "exp": issued + ACCESS_TOKEN_TTL,
    }
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str, secret: str) -> dict:
    return jwt.decode(token, secret, algorithms=[JWT_ALGORITHM])
