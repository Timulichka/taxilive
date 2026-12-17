import secrets
from datetime import UTC, datetime, timedelta

import pytest

from app.domain import (
    CodeExpiredError,
    CodeNotRequestedError,
    InvalidCodeError,
    InvalidPhoneError,
    ResendTooSoonError,
    Role,
    SmsCodeService,
    TooManyAttemptsError,
    User,
    UserRepository,
    create_access_token,
    decode_access_token,
    has_permission,
    normalize_phone,
)

T0 = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
PHONE = "+380501234567"
SECRET = secrets.token_urlsafe(32)  # ключ генерується під час тесту, не зберігається в коді


@pytest.mark.parametrize(
    "raw",
    ["+380501234567", "380501234567", "0501234567", "050 123 45 67", "+38 (050) 123-45-67"],
)
def test_normalize_phone_accepts_ukrainian_formats(raw):
    assert normalize_phone(raw) == PHONE


@pytest.mark.parametrize("raw", ["", "12345", "+48501234567", "05012345", "+3805012345678"])
def test_normalize_phone_rejects_invalid(raw):
    with pytest.raises(InvalidPhoneError):
        normalize_phone(raw)


def test_issue_returns_six_digit_code():
    code = SmsCodeService().issue(PHONE, T0)
    assert len(code) == 6 and code.isdigit()


def test_verify_correct_code_consumes_it():
    svc = SmsCodeService()
    code = svc.issue(PHONE, T0)
    svc.verify(PHONE, code, T0 + timedelta(minutes=1))
    with pytest.raises(CodeNotRequestedError):
        svc.verify(PHONE, code, T0 + timedelta(minutes=1))


def test_verify_expired_code():
    svc = SmsCodeService()
    code = svc.issue(PHONE, T0)
    with pytest.raises(CodeExpiredError):
        svc.verify(PHONE, code, T0 + timedelta(minutes=5, seconds=1))


def test_three_wrong_attempts_block_code():
    svc = SmsCodeService()
    code = svc.issue(PHONE, T0)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(2):
        with pytest.raises(InvalidCodeError):
            svc.verify(PHONE, wrong, T0)
    with pytest.raises(TooManyAttemptsError):
        svc.verify(PHONE, wrong, T0)
    with pytest.raises(CodeNotRequestedError):
        svc.verify(PHONE, code, T0)


def test_resend_cooldown():
    svc = SmsCodeService()
    svc.issue(PHONE, T0)
    with pytest.raises(ResendTooSoonError):
        svc.issue(PHONE, T0 + timedelta(seconds=30))
    assert svc.issue(PHONE, T0 + timedelta(seconds=61))


@pytest.mark.parametrize(
    ("role", "permission", "expected"),
    [
        (Role.PASSENGER, "ride:create", True),
        (Role.PASSENGER, "tariff:manage", False),
        (Role.DRIVER, "location:publish", True),
        (Role.DRIVER, "ride:assign_manual", False),
        (Role.DISPATCHER, "ride:assign_manual", True),
        (Role.ADMIN, "tariff:manage", True),
    ],
)
def test_role_permissions(role, permission, expected):
    assert has_permission(role, permission) is expected


def test_repository_returns_same_user_for_same_phone():
    repo = UserRepository()
    first = repo.get_or_create(PHONE, Role.DRIVER)
    second = repo.get_or_create(PHONE, Role.PASSENGER)
    assert first == second and second.role is Role.DRIVER
    assert repo.get_by_id(first.id) == first
    assert repo.get_by_id(999) is None


def test_jwt_roundtrip_and_expiry():
    user = User(id=7, phone=PHONE, role=Role.DRIVER)
    now = datetime.now(UTC)
    claims = decode_access_token(create_access_token(user, SECRET, now), SECRET)
    assert claims["sub"] == "7" and claims["role"] == "driver"
    assert claims["exp"] - claims["iat"] == 15 * 60
