"""Доступність шлюзу і кожного сервісу (проби liveness/readiness)."""

import pytest

pytestmark = pytest.mark.api

SERVICES = ["users", "rides", "dispatch", "location"]


def test_gateway_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.text.strip() == "ok"


@pytest.mark.parametrize("svc", SERVICES)
def test_service_health(client, svc):
    r = client.get(f"/api/{svc}/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


@pytest.mark.parametrize("svc", SERVICES)
def test_service_ready(client, svc):
    r = client.get(f"/api/{svc}/ready")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "ready"
