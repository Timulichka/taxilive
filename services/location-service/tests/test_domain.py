from datetime import UTC, datetime, timedelta

import pytest

from app.domain import (
    InvalidCoordinatesError,
    LocationStore,
    Point,
    TooFrequentUpdateError,
    eta_minutes,
    haversine_km,
    validate_point,
)

T0 = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
P = Point(50.4501, 30.5234)


@pytest.mark.parametrize(("lat", "lon"), [(91, 0), (-91, 0), (0, 181), (0, -181)])
def test_invalid_coordinates(lat, lon):
    with pytest.raises(InvalidCoordinatesError):
        validate_point(lat, lon)


def test_valid_coordinates():
    assert validate_point(50.45, 30.52) == Point(50.45, 30.52)


def test_haversine_one_degree_latitude():
    assert haversine_km(Point(50, 30), Point(51, 30)) == pytest.approx(111.2, abs=0.2)


@pytest.mark.parametrize(
    ("distance", "expected"),
    [(0, 0), (0.05, 1), (1, 4), (5, 16), (10, 32)],
)
def test_eta_minutes(distance, expected):
    # 1 км * 1.3 / 25 км/год * 60 = 3.12 хв -> 4 хв
    assert eta_minutes(distance) == expected


def test_eta_custom_speed():
    assert eta_minutes(10, speed_kmh=60) == 13


@pytest.mark.parametrize(("distance", "speed"), [(-1, 25), (1, 0)])
def test_eta_rejects_invalid_input(distance, speed):
    with pytest.raises(ValueError):
        eta_minutes(distance, speed)


def test_store_keeps_last_position():
    store = LocationStore()
    store.update(1, P, T0)
    moved = Point(50.4510, 30.5240)
    store.update(1, moved, T0 + timedelta(seconds=4))
    assert store.last(1).point == moved
    assert store.last(2) is None


def test_store_rejects_too_frequent_and_out_of_order():
    store = LocationStore()
    store.update(1, P, T0)
    with pytest.raises(TooFrequentUpdateError):
        store.update(1, P, T0 + timedelta(milliseconds=500))
    with pytest.raises(TooFrequentUpdateError):
        store.update(1, P, T0 - timedelta(seconds=1))


def test_stale_detection():
    store = LocationStore()
    assert store.is_stale(1, T0)
    store.update(1, P, T0)
    assert not store.is_stale(1, T0 + timedelta(seconds=10))
    assert store.is_stale(1, T0 + timedelta(seconds=16))
