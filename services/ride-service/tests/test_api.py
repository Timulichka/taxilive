import pytest
from fastapi.testclient import TestClient

from app.main import create_app

RIDE = {
    "passenger_id": 1,
    "pickup": {"lat": 50.4501, "lon": 30.5234},
    "dropoff": {"lat": 50.4019, "lon": 30.4492},
}


@pytest.fixture
def client():
    return TestClient(create_app())


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_ride_lifecycle(client):
    ride = client.post("/rides", json=RIDE)
    assert ride.status_code == 201
    ride_id = ride.json()["id"]

    steps = [
        {"status": "assigned", "driver_id": 10},
        {"status": "driver_arrived"},
        {"status": "in_progress"},
        {"status": "completed"},
    ]
    for step in steps:
        resp = client.post(f"/rides/{ride_id}/status", json=step)
        assert resp.status_code == 200, resp.text
    body = client.get(f"/rides/{ride_id}").json()
    assert body["status"] == "completed" and len(body["history"]) == 5

    rated = client.post(f"/rides/{ride_id}/rating", json={"by": "passenger", "score": 5})
    assert rated.json()["passenger_rating"] == 5
    again = client.post(f"/rides/{ride_id}/rating", json={"by": "passenger", "score": 4})
    assert again.status_code == 409

    history = client.get("/rides", params={"passenger_id": 1}).json()
    assert [r["id"] for r in history] == [ride_id]


def test_invalid_transition_returns_409(client):
    ride_id = client.post("/rides", json=RIDE).json()["id"]
    resp = client.post(f"/rides/{ride_id}/status", json={"status": "completed"})
    assert resp.status_code == 409


def test_second_active_ride_rejected(client):
    client.post("/rides", json=RIDE)
    assert client.post("/rides", json=RIDE).status_code == 409


def test_active_rides_for_dispatcher(client):
    client.post("/rides", json=RIDE)
    client.post("/rides", json={**RIDE, "passenger_id": 2})
    assert len(client.get("/rides").json()) == 2


def test_unknown_ride_returns_404(client):
    assert client.get("/rides/42").status_code == 404
    assert client.post("/rides/42/status", json={"status": "cancelled"}).status_code == 404


def test_invalid_coordinates_rejected(client):
    bad = {**RIDE, "pickup": {"lat": 120, "lon": 30}}
    assert client.post("/rides", json=bad).status_code == 422
