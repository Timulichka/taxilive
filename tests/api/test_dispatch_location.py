"""dispatch-service (підбір водія в радіусі 5 км, FR-4) і location-service (ETA, FR-5)."""

import pytest

from helpers import near

pytestmark = pytest.mark.api


def set_available(client, driver_id, p):
    return client.put(
        f"/api/dispatch/drivers/{driver_id}/availability", json={**p, "available": True}
    )


def test_dispatch_offers_nearest_driver_and_decline(client, new_id, point):
    driver_id = new_id
    assert set_available(client, driver_id, near(point)).status_code == 204

    r = client.post("/api/dispatch/dispatch", json={"ride_id": new_id, **point})
    assert r.status_code == 201
    body = r.json()
    assert body["state"] == "offering"
    assert body["offered_to"]["driver_id"] == driver_id
    assert 0.5 < body["offered_to"]["distance_km"] < 2

    declined = client.post(
        f"/api/dispatch/dispatch/{new_id}/decline", json={"driver_id": driver_id}
    )
    assert declined.status_code == 200
    assert declined.json()["state"] == "no_drivers"


def test_dispatch_without_drivers_nearby(client, new_id, point):
    r = client.post("/api/dispatch/dispatch", json={"ride_id": new_id, **point})
    assert r.status_code == 201
    assert r.json()["state"] == "no_drivers"


def test_location_publish_read_and_eta(client, new_id, point):
    r = client.post(f"/api/location/drivers/{new_id}/location", json=point)
    assert r.status_code == 201

    got = client.get(f"/api/location/drivers/{new_id}/location")
    assert got.status_code == 200
    body = got.json()
    assert (body["lat"], body["lon"]) == (point["lat"], point["lon"])
    assert body["stale"] is False

    target = near(point)
    eta = client.get("/api/location/eta", params={"driver_id": new_id, **target})
    assert eta.status_code == 200
    assert 0.5 < eta.json()["distance_km"] < 2
    assert eta.json()["eta_min"] >= 1


def test_location_too_frequent(client, new_id, point):
    assert client.post(f"/api/location/drivers/{new_id}/location", json=point).status_code == 201
    r = client.post(f"/api/location/drivers/{new_id}/location", json=point)
    assert r.status_code == 429


def test_unknown_driver_location(client, new_id):
    assert client.get(f"/api/location/drivers/{new_id}/location").status_code == 404
