from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

T0 = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)


class Clock:
    def __init__(self):
        self.now = T0

    def __call__(self):
        return self.now


@pytest.fixture
def ctx():
    clock = Clock()
    return TestClient(create_app(clock=clock)), clock


def test_health(ctx):
    client, _ = ctx
    assert client.get("/health").json()["service"] == "location-service"


def test_publish_and_read(ctx):
    client, clock = ctx
    resp = client.post("/drivers/7/location", json={"lat": 50.4501, "lon": 30.5234})
    assert resp.status_code == 201
    clock.now = T0 + timedelta(seconds=20)
    body = client.get("/drivers/7/location").json()
    assert body["lat"] == 50.4501 and body["stale"] is True


def test_publish_validation(ctx):
    client, _ = ctx
    assert client.post("/drivers/7/location", json={"lat": 95, "lon": 30}).status_code == 422
    client.post("/drivers/7/location", json={"lat": 50, "lon": 30})
    assert client.post("/drivers/7/location", json={"lat": 50, "lon": 30}).status_code == 429


def test_eta(ctx):
    client, _ = ctx
    client.post("/drivers/7/location", json={"lat": 50.4600, "lon": 30.5234})
    body = client.get("/eta", params={"driver_id": 7, "lat": 50.4501, "lon": 30.5234}).json()
    assert body["distance_km"] == pytest.approx(1.1, abs=0.05)
    assert body["eta_min"] == 4


def test_unknown_driver_404(ctx):
    client, _ = ctx
    assert client.get("/drivers/1/location").status_code == 404
    assert client.get("/eta", params={"driver_id": 1, "lat": 50, "lon": 30}).status_code == 404


def test_websocket_tracking(ctx):
    client, clock = ctx
    with client.websocket_connect("/ws/drivers/7") as ws:
        assert ws.receive_json() == {"driver_id": 7, "error": "unknown"}
        # Нові координати надходять без запиту клієнта (push-розсилка)
        client.post("/drivers/7/location", json={"lat": 50.45, "lon": 30.52})
        assert ws.receive_json()["lat"] == 50.45
        clock.now = T0 + timedelta(seconds=5)
        client.post("/drivers/7/location", json={"lat": 50.46, "lon": 30.52})
        assert ws.receive_json()["lat"] == 50.46
        # Будь-яке повідомлення клієнта - запит поточної позиції
        ws.send_text("now")
        body = ws.receive_json()
        assert body["lat"] == 50.46 and body["stale"] is False


def test_served_by_header(ctx):
    client, _ = ctx
    assert client.get("/health").headers["x-served-by"]
