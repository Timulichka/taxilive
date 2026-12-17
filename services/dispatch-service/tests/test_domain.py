from datetime import UTC, datetime, timedelta

import pytest

from app.domain import (
    DispatchError,
    DispatchSession,
    DispatchState,
    Driver,
    Point,
    find_candidates,
    haversine_km,
)

T0 = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
MAIDAN = Point(50.4501, 30.5234)


def test_haversine_zero_distance():
    assert haversine_km(MAIDAN, MAIDAN) == 0


def test_haversine_known_distance_kyiv_lviv():
    lviv = Point(49.8397, 24.0297)
    assert haversine_km(MAIDAN, lviv) == pytest.approx(469, abs=3)


def test_haversine_is_symmetric():
    other = Point(50.4019, 30.4492)
    assert haversine_km(MAIDAN, other) == pytest.approx(haversine_km(other, MAIDAN))


def drivers():
    return [
        Driver(1, Point(50.4600, 30.5234)),  # ~1.1 km
        Driver(2, Point(50.4501, 30.5300)),  # ~0.47 km
        Driver(3, Point(50.5200, 30.5234)),  # ~7.8 km - поза радіусом
        Driver(4, Point(50.4510, 30.5240), available=False),  # зайнятий
        Driver(5, Point(50.4700, 30.5234)),  # ~2.2 km
    ]


def test_find_candidates_sorted_and_filtered():
    found = find_candidates(drivers(), MAIDAN)
    assert [c.driver_id for c in found] == [2, 1, 5]
    assert all(c.distance_km <= 5 for c in found)


def test_find_candidates_limit_and_exclude():
    found = find_candidates(drivers(), MAIDAN, limit=2, exclude=frozenset({2}))
    assert [c.driver_id for c in found] == [1, 5]


def test_find_candidates_empty_when_nobody_nearby():
    assert find_candidates([Driver(3, Point(50.52, 30.52))], MAIDAN) == []


def session():
    return DispatchSession(77, find_candidates(drivers(), MAIDAN), T0)


def test_first_offer_goes_to_nearest():
    s = session()
    assert s.state is DispatchState.OFFERING
    assert s.current.driver_id == 2


def test_decline_moves_to_next_candidate():
    s = session()
    s.decline(2, T0 + timedelta(seconds=5))
    assert s.current.driver_id == 1
    assert s.declined == {2}


def test_timeout_moves_to_next_candidate():
    s = session()
    s.expire_if_needed(T0 + timedelta(seconds=14))
    assert s.current.driver_id == 2
    s.expire_if_needed(T0 + timedelta(seconds=31))
    assert s.current.driver_id == 5


def test_accept_by_offered_driver():
    s = session()
    s.accept(2, T0 + timedelta(seconds=3))
    assert s.state is DispatchState.ACCEPTED and s.accepted_driver == 2
    assert s.current is None


def test_accept_by_wrong_driver_fails():
    with pytest.raises(DispatchError):
        session().accept(5, T0)


def test_late_accept_after_timeout_fails():
    s = session()
    with pytest.raises(DispatchError):
        s.accept(2, T0 + timedelta(seconds=16))


def test_all_declined_means_no_drivers():
    s = session()
    for driver_id in (2, 1, 5):
        s.decline(driver_id, T0)
    assert s.state is DispatchState.NO_DRIVERS


def test_session_without_candidates():
    s = DispatchSession(1, [], T0)
    assert s.state is DispatchState.NO_DRIVERS and s.offered_at is None
