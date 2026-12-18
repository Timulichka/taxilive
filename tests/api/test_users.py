"""user-service: SMS-код і JWT (FR-1, FR-2)."""

import pytest

pytestmark = pytest.mark.api


def test_request_code_normalizes_phone(client, local_phone):
    r = client.post("/api/users/auth/request-code", json={"phone": local_phone})
    assert r.status_code == 202
    body = r.json()
    assert body["phone"] == "+38" + local_phone
    assert body["expires_in"] > 0


def test_request_code_rejects_invalid_phone(client):
    r = client.post("/api/users/auth/request-code", json={"phone": "12345"})
    assert r.status_code == 422


def test_resend_too_soon(client, local_phone):
    assert (
        client.post("/api/users/auth/request-code", json={"phone": local_phone}).status_code == 202
    )
    r = client.post("/api/users/auth/request-code", json={"phone": local_phone})
    assert r.status_code == 429


def test_verify_with_wrong_code(client, local_phone):
    client.post("/api/users/auth/request-code", json={"phone": local_phone})
    r = client.post("/api/users/auth/verify", json={"phone": local_phone, "code": "xxxxxx"})
    assert r.status_code == 401


def test_verify_without_requested_code(client, local_phone):
    r = client.post("/api/users/auth/verify", json={"phone": local_phone, "code": "123456"})
    assert r.status_code == 401


@pytest.mark.parametrize("header", [None, "Bearer not-a-jwt", "Basic abc"])
def test_me_requires_valid_bearer_token(client, header):
    headers = {"Authorization": header} if header else {}
    r = client.get("/api/users/users/me", headers=headers)
    assert r.status_code == 401
