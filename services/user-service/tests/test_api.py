import secrets
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

T0 = datetime.now(UTC)


class Clock:
    def __init__(self):
        self.now = T0

    def __call__(self):
        return self.now


@pytest.fixture
def ctx(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", secrets.token_urlsafe(32))
    clock = Clock()
    app = create_app(clock=clock)
    return TestClient(app), app, clock


def last_code(app):
    return app.state.sms.outbox[-1][1].split()[-1]


def test_health(ctx):
    client, _, _ = ctx
    assert client.get("/health").json() == {"status": "ok", "service": "user-service"}


def test_full_login_flow(ctx):
    client, app, clock = ctx
    resp = client.post("/auth/request-code", json={"phone": "050 123 45 67"})
    assert resp.status_code == 202
    assert resp.json() == {"phone": "+380501234567", "expires_in": 300}

    resp = client.post(
        "/auth/verify",
        json={"phone": "+380501234567", "code": last_code(app), "role": "driver"},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]

    me = client.get("/users/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    body = me.json()
    assert body["role"] == "driver" and "location:publish" in body["permissions"]


def test_invalid_phone_returns_422(ctx):
    client, _, _ = ctx
    assert client.post("/auth/request-code", json={"phone": "123"}).status_code == 422
    resp = client.post("/auth/verify", json={"phone": "123", "code": "000000"})
    assert resp.status_code == 422


def test_resend_too_soon_returns_429(ctx):
    client, _, _ = ctx
    client.post("/auth/request-code", json={"phone": "0501234567"})
    assert client.post("/auth/request-code", json={"phone": "0501234567"}).status_code == 429


def test_wrong_code_then_lockout(ctx):
    client, app, _ = ctx
    client.post("/auth/request-code", json={"phone": "0501234567"})
    wrong = "000000" if last_code(app) != "000000" else "111111"
    payload = {"phone": "0501234567", "code": wrong}
    assert client.post("/auth/verify", json=payload).status_code == 401
    assert client.post("/auth/verify", json=payload).status_code == 401
    assert client.post("/auth/verify", json=payload).status_code == 429


@pytest.mark.parametrize("header", ["", "Basic abc", "Bearer not-a-jwt"])
def test_me_requires_valid_token(ctx, header):
    client, _, _ = ctx
    assert client.get("/users/me", headers={"Authorization": header}).status_code == 401
