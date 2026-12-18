"""ride-service: створення поїздки і скінченний автомат статусів (FR-7, FR-10)."""

import pytest

from helpers import near

pytestmark = pytest.mark.api


def create_ride(client, passenger_id, pickup):
    return client.post(
        "/api/rides/rides",
        json={"passenger_id": passenger_id, "pickup": pickup, "dropoff": near(pickup, 0.05)},
    )


def test_create_and_read_ride(client, new_id, point):
    r = create_ride(client, new_id, point)
    assert r.status_code == 201
    ride = r.json()
    assert ride["status"] == "created"
    assert ride["driver_id"] is None
    assert [h["status"] for h in ride["history"]] == ["created"]

    got = client.get(f"/api/rides/rides/{ride['id']}")
    assert got.status_code == 200
    assert got.json()["pickup"] == point

    listed = client.get("/api/rides/rides", params={"passenger_id": new_id})
    assert [x["id"] for x in listed.json()] == [ride["id"]]


def test_second_active_ride_is_rejected(client, new_id, point):
    assert create_ride(client, new_id, point).status_code == 201
    assert create_ride(client, new_id, point).status_code == 409


def test_cancelled_ride_allows_new_one(client, new_id, point):
    ride = create_ride(client, new_id, point).json()
    r = client.post(f"/api/rides/rides/{ride['id']}/status", json={"status": "cancelled"})
    assert r.status_code == 200
    assert r.json()["status"] == "cancelled"
    assert create_ride(client, new_id, point).status_code == 201


def test_invalid_transition(client, new_id, point):
    ride = create_ride(client, new_id, point).json()
    r = client.post(f"/api/rides/rides/{ride['id']}/status", json={"status": "completed"})
    assert r.status_code == 409


def test_assign_requires_driver(client, new_id, point):
    ride = create_ride(client, new_id, point).json()
    r = client.post(f"/api/rides/rides/{ride['id']}/status", json={"status": "assigned"})
    assert r.status_code == 409


def test_rating_only_after_completion(client, new_id, point):
    ride = create_ride(client, new_id, point).json()
    r = client.post(f"/api/rides/rides/{ride['id']}/rating", json={"by": "passenger", "score": 5})
    assert r.status_code == 409


def test_unknown_ride(client):
    assert client.get("/api/rides/rides/999999999").status_code == 404


def test_invalid_coordinates(client, new_id):
    r = client.post(
        "/api/rides/rides",
        json={
            "passenger_id": new_id,
            "pickup": {"lat": 100, "lon": 30},
            "dropoff": {"lat": 50, "lon": 30},
        },
    )
    assert r.status_code == 422
