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
    client = TestClient(create_app(clock=clock))
    for driver_id, lat in ((1, 50.4600), (2, 50.4520), (3, 50.5200)):
        client.put(f"/drivers/{driver_id}/availability", json={"lat": lat, "lon": 30.5234})
    return client, clock


def start(client):
    return client.post("/dispatch", json={"ride_id": 10, "lat": 50.4501, "lon": 30.5234})


def test_health(ctx):
    client, _ = ctx
    assert client.get("/health").json()["service"] == "dispatch-service"


def test_dispatch_offers_nearest_driver(ctx):
    client, _ = ctx
    body = start(client).json()
    assert body["state"] == "offering"
    assert body["offered_to"]["driver_id"] == 2
    assert [c["driver_id"] for c in body["candidates"]] == [2, 1]


def test_decline_then_accept(ctx):
    client, _ = ctx
    start(client)
    body = client.post("/dispatch/10/decline", json={"driver_id": 2}).json()
    assert body["offered_to"]["driver_id"] == 1
    body = client.post("/dispatch/10/accept", json={"driver_id": 1}).json()
    assert body["state"] == "accepted" and body["accepted_driver"] == 1
    # водій став зайнятим і не потрапляє в наступний підбір
    again = client.post("/dispatch", json={"ride_id": 11, "lat": 50.4501, "lon": 30.5234})
    assert [c["driver_id"] for c in again.json()["candidates"]] == [2]


def test_timeout_is_applied_on_read(ctx):
    client, clock = ctx
    start(client)
    clock.now = T0 + timedelta(seconds=16)
    assert client.get("/dispatch/10").json()["offered_to"]["driver_id"] == 1


def test_wrong_driver_gets_409(ctx):
    client, _ = ctx
    start(client)
    assert client.post("/dispatch/10/accept", json={"driver_id": 1}).status_code == 409
    assert client.post("/dispatch/10/decline", json={"driver_id": 1}).status_code == 409


def test_unknown_dispatch_404(ctx):
    client, _ = ctx
    assert client.get("/dispatch/999").status_code == 404
