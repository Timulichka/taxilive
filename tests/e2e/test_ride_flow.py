"""Наскрізний сценарій: пасажир замовляє поїздку, диспетчер призначає найближчого водія,
водій везе пасажира, обидва ставлять оцінки. Усі виклики йдуть через шлюз фронтенду,
як у браузері, тому сценарій перевіряє і маршрутизацію nginx/Ingress."""

import random

import pytest

from helpers import near

pytestmark = pytest.mark.e2e


def test_order_ride_end_to_end(client, point):
    rng = random.SystemRandom()
    passenger_id = rng.randint(10**6, 2 * 10**9)
    driver_id = rng.randint(10**6, 2 * 10**9)
    driver_at = near(point)

    # 1. Водій виходить на лінію і передає координати
    r = client.put(
        f"/api/dispatch/drivers/{driver_id}/availability", json={**driver_at, "available": True}
    )
    assert r.status_code == 204
    assert (
        client.post(f"/api/location/drivers/{driver_id}/location", json=driver_at).status_code
        == 201
    )

    # 2. Пасажир створює замовлення
    r = client.post(
        "/api/rides/rides",
        json={"passenger_id": passenger_id, "pickup": point, "dropoff": near(point, 0.05)},
    )
    assert r.status_code == 201
    ride_id = r.json()["id"]

    # 3. Підбір: пропозиція найближчому водію, водій приймає
    r = client.post("/api/dispatch/dispatch", json={"ride_id": ride_id, **point})
    assert r.status_code == 201
    assert r.json()["offered_to"]["driver_id"] == driver_id
    r = client.post(f"/api/dispatch/dispatch/{ride_id}/accept", json={"driver_id": driver_id})
    assert r.status_code == 200
    assert r.json()["state"] == "accepted"
    assert r.json()["accepted_driver"] == driver_id

    # 4. Поїздка отримує водія; пасажир бачить час подачі
    r = client.post(
        f"/api/rides/rides/{ride_id}/status", json={"status": "assigned", "driver_id": driver_id}
    )
    assert r.status_code == 200
    assert r.json()["driver_id"] == driver_id
    eta = client.get("/api/location/eta", params={"driver_id": driver_id, **point})
    assert eta.status_code == 200
    assert eta.json()["eta_min"] >= 1

    # 5. Водій прибув, поїздка почалась і завершилась
    for status in ["driver_arrived", "in_progress", "completed"]:
        r = client.post(f"/api/rides/rides/{ride_id}/status", json={"status": status})
        assert r.status_code == 200, (status, r.text)
        assert r.json()["status"] == status

    # 6. Оцінки обох сторін; повторна оцінка пасажира заборонена
    r = client.post(f"/api/rides/rides/{ride_id}/rating", json={"by": "passenger", "score": 5})
    assert r.status_code == 200
    r = client.post(f"/api/rides/rides/{ride_id}/rating", json={"by": "driver", "score": 4})
    assert r.status_code == 200
    again = client.post(f"/api/rides/rides/{ride_id}/rating", json={"by": "passenger", "score": 1})
    assert again.status_code == 409

    # 7. Підсумок: повна історія статусів і обидві оцінки
    ride = client.get(f"/api/rides/rides/{ride_id}").json()
    assert [h["status"] for h in ride["history"]] == [
        "created",
        "assigned",
        "driver_arrived",
        "in_progress",
        "completed",
    ]
    assert (ride["passenger_rating"], ride["driver_rating"]) == (5, 4)
