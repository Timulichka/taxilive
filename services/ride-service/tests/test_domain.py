from datetime import UTC, datetime, timedelta

import pytest

from app.domain import (
    InvalidTransitionError,
    Point,
    RatingError,
    RideRepository,
    RideStatus,
    can_transition,
    rate,
    transition,
)

T0 = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
KYIV = Point(50.4501, 30.5234)
AIRPORT = Point(50.4019, 30.4492)


def new_ride(repo=None):
    return (repo or RideRepository()).create(1, KYIV, AIRPORT, T0)


def complete(ride):
    transition(ride, RideStatus.ASSIGNED, T0 + timedelta(minutes=1), driver_id=10)
    transition(ride, RideStatus.DRIVER_ARRIVED, T0 + timedelta(minutes=6))
    transition(ride, RideStatus.IN_PROGRESS, T0 + timedelta(minutes=7))
    transition(ride, RideStatus.COMPLETED, T0 + timedelta(minutes=30))
    return ride


def test_new_ride_has_created_status_and_history():
    ride = new_ride()
    assert ride.status is RideStatus.CREATED
    assert ride.history == [(RideStatus.CREATED, T0)]
    assert ride.is_active


def test_happy_path_records_every_status_with_time():
    ride = complete(new_ride())
    assert ride.status is RideStatus.COMPLETED
    assert [s for s, _ in ride.history] == [
        RideStatus.CREATED,
        RideStatus.ASSIGNED,
        RideStatus.DRIVER_ARRIVED,
        RideStatus.IN_PROGRESS,
        RideStatus.COMPLETED,
    ]
    assert ride.driver_id == 10
    assert not ride.is_active


@pytest.mark.parametrize(
    ("current", "target", "allowed"),
    [
        (RideStatus.CREATED, RideStatus.ASSIGNED, True),
        (RideStatus.CREATED, RideStatus.IN_PROGRESS, False),
        (RideStatus.ASSIGNED, RideStatus.CANCELLED, True),
        (RideStatus.IN_PROGRESS, RideStatus.CANCELLED, False),
        (RideStatus.COMPLETED, RideStatus.CREATED, False),
        (RideStatus.CANCELLED, RideStatus.ASSIGNED, False),
    ],
)
def test_transition_table(current, target, allowed):
    assert can_transition(current, target) is allowed


def test_invalid_transition_raises():
    ride = new_ride()
    with pytest.raises(InvalidTransitionError):
        transition(ride, RideStatus.COMPLETED, T0)
    assert ride.status is RideStatus.CREATED


def test_assign_requires_driver():
    with pytest.raises(InvalidTransitionError):
        transition(new_ride(), RideStatus.ASSIGNED, T0)


def test_cancel_before_trip_starts():
    ride = new_ride()
    transition(ride, RideStatus.CANCELLED, T0 + timedelta(minutes=2))
    assert ride.status is RideStatus.CANCELLED and not ride.is_active


def test_mutual_rating_after_completion():
    ride = complete(new_ride())
    rate(ride, "passenger", 5)
    rate(ride, "driver", 4)
    assert (ride.passenger_rating, ride.driver_rating) == (5, 4)


@pytest.mark.parametrize("score", [0, 6, -1])
def test_rating_out_of_range(score):
    with pytest.raises(RatingError):
        rate(complete(new_ride()), "passenger", score)


def test_rating_rules():
    ride = new_ride()
    with pytest.raises(RatingError):
        rate(ride, "passenger", 5)  # ще не завершена
    complete(ride)
    rate(ride, "passenger", 5)
    with pytest.raises(RatingError):
        rate(ride, "passenger", 4)  # повторна оцінка
    rate(ride, "driver", 5)
    with pytest.raises(RatingError):
        rate(ride, "driver", 3)
    with pytest.raises(RatingError):
        rate(ride, "dispatcher", 3)


def test_repository_queries():
    repo = RideRepository()
    first = new_ride(repo)
    transition(first, RideStatus.CANCELLED, T0)
    second = repo.create(1, KYIV, AIRPORT, T0)
    other = repo.create(2, KYIV, AIRPORT, T0)
    assert repo.history_for_passenger(1) == [first, second]
    assert repo.active() == [second, other]
    assert repo.has_active_ride(1)
    assert repo.get(999) is None
