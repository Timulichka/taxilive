"""Бізнес-логіка ride-service: життєвий цикл поїздки та взаємні оцінки (FR-7, FR-10, FR-11)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class RideStatus(StrEnum):
    CREATED = "created"
    ASSIGNED = "assigned"
    DRIVER_ARRIVED = "driver_arrived"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


# Скінченний автомат статусів поїздки: допустимі переходи
TRANSITIONS: dict[RideStatus, frozenset[RideStatus]] = {
    RideStatus.CREATED: frozenset({RideStatus.ASSIGNED, RideStatus.CANCELLED}),
    RideStatus.ASSIGNED: frozenset({RideStatus.DRIVER_ARRIVED, RideStatus.CANCELLED}),
    RideStatus.DRIVER_ARRIVED: frozenset({RideStatus.IN_PROGRESS, RideStatus.CANCELLED}),
    RideStatus.IN_PROGRESS: frozenset({RideStatus.COMPLETED}),
    RideStatus.COMPLETED: frozenset(),
    RideStatus.CANCELLED: frozenset(),
}

ACTIVE_STATUSES = frozenset(
    {RideStatus.CREATED, RideStatus.ASSIGNED, RideStatus.DRIVER_ARRIVED, RideStatus.IN_PROGRESS}
)


class RideError(Exception):
    """Базова помилка доменної логіки поїздки."""


class InvalidTransitionError(RideError):
    pass


class RatingError(RideError):
    pass


@dataclass(frozen=True)
class Point:
    lat: float
    lon: float


@dataclass
class Ride:
    id: int
    passenger_id: int
    pickup: Point
    dropoff: Point
    created_at: datetime
    status: RideStatus = RideStatus.CREATED
    driver_id: int | None = None
    history: list[tuple[RideStatus, datetime]] = field(default_factory=list)
    passenger_rating: int | None = None  # оцінка, яку пасажир поставив водієві
    driver_rating: int | None = None  # оцінка, яку водій поставив пасажирові

    def __post_init__(self) -> None:
        if not self.history:
            self.history.append((self.status, self.created_at))

    @property
    def is_active(self) -> bool:
        return self.status in ACTIVE_STATUSES


def can_transition(current: RideStatus, target: RideStatus) -> bool:
    return target in TRANSITIONS[current]


def transition(ride: Ride, target: RideStatus, now: datetime, driver_id: int | None = None) -> Ride:
    """Змінює статус поїздки з фіксацією часу (FR-7)."""
    if not can_transition(ride.status, target):
        raise InvalidTransitionError(f"Перехід {ride.status} -> {target} заборонено")
    if target is RideStatus.ASSIGNED:
        if driver_id is None:
            raise InvalidTransitionError("Для призначення потрібен driver_id")
        ride.driver_id = driver_id
    ride.status = target
    ride.history.append((target, now))
    return ride


def rate(ride: Ride, by: str, score: int) -> Ride:
    """Взаємна оцінка 1-5 після завершення поїздки (FR-10)."""
    if ride.status is not RideStatus.COMPLETED:
        raise RatingError("Оцінити можна лише завершену поїздку")
    if not 1 <= score <= 5:
        raise RatingError("Оцінка має бути від 1 до 5")
    if by == "passenger":
        if ride.passenger_rating is not None:
            raise RatingError("Пасажир уже оцінив цю поїздку")
        ride.passenger_rating = score
    elif by == "driver":
        if ride.driver_rating is not None:
            raise RatingError("Водій уже оцінив цю поїздку")
        ride.driver_rating = score
    else:
        raise RatingError("Оцінювати може лише пасажир або водій")
    return ride


@dataclass
class RideRepository:
    """Сховище поїздок у пам'яті (на наступних етапах - PostgreSQL)."""

    _rides: dict[int, Ride] = field(default_factory=dict)

    def create(self, passenger_id: int, pickup: Point, dropoff: Point, now: datetime) -> Ride:
        ride = Ride(
            id=len(self._rides) + 1,
            passenger_id=passenger_id,
            pickup=pickup,
            dropoff=dropoff,
            created_at=now,
        )
        self._rides[ride.id] = ride
        return ride

    def get(self, ride_id: int) -> Ride | None:
        return self._rides.get(ride_id)

    def history_for_passenger(self, passenger_id: int) -> list[Ride]:
        return [r for r in self._rides.values() if r.passenger_id == passenger_id]

    def active(self) -> list[Ride]:
        return [r for r in self._rides.values() if r.is_active]

    def has_active_ride(self, passenger_id: int) -> bool:
        return any(r.is_active for r in self.history_for_passenger(passenger_id))
