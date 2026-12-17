"""Бізнес-логіка dispatch-service: пошук найближчих водіїв і пропозиція замовлення (FR-4)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum

EARTH_RADIUS_KM = 6371.0088
SEARCH_RADIUS_KM = 5.0
OFFER_TIMEOUT = timedelta(seconds=15)
MAX_CANDIDATES = 5


@dataclass(frozen=True)
class Point:
    lat: float
    lon: float


def haversine_km(a: Point, b: Point) -> float:
    """Відстань між двома точками на сфері Землі за формулою гаверсинусів, км."""
    lat1, lon1, lat2, lon2 = map(math.radians, (a.lat, a.lon, b.lat, b.lon))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


@dataclass
class Driver:
    id: int
    position: Point
    available: bool = True


@dataclass(frozen=True)
class Candidate:
    driver_id: int
    distance_km: float


def find_candidates(
    drivers: list[Driver],
    pickup: Point,
    radius_km: float = SEARCH_RADIUS_KM,
    limit: int = MAX_CANDIDATES,
    exclude: frozenset[int] = frozenset(),
) -> list[Candidate]:
    """Вільні водії в радіусі подачі, відсортовані за відстанню до точки подачі."""
    found = [
        Candidate(d.id, round(haversine_km(d.position, pickup), 3))
        for d in drivers
        if d.available and d.id not in exclude
    ]
    in_radius = [c for c in found if c.distance_km <= radius_km]
    return sorted(in_radius, key=lambda c: (c.distance_km, c.driver_id))[:limit]


class DispatchState(StrEnum):
    OFFERING = "offering"
    ACCEPTED = "accepted"
    NO_DRIVERS = "no_drivers"


class DispatchError(Exception):
    pass


@dataclass
class DispatchSession:
    """Пропонує замовлення кандидатам по черзі; відмова або тайм-аут - наступному."""

    ride_id: int
    candidates: list[Candidate]
    started_at: datetime
    position: int = 0
    offered_at: datetime | None = None
    declined: set[int] = field(default_factory=set)
    accepted_driver: int | None = None

    def __post_init__(self) -> None:
        self.offered_at = self.started_at if self.candidates else None

    @property
    def state(self) -> DispatchState:
        if self.accepted_driver is not None:
            return DispatchState.ACCEPTED
        if self.position >= len(self.candidates):
            return DispatchState.NO_DRIVERS
        return DispatchState.OFFERING

    @property
    def current(self) -> Candidate | None:
        if self.state is DispatchState.OFFERING:
            return self.candidates[self.position]
        return None

    def _next(self, now: datetime) -> None:
        current = self.current
        if current is not None:
            self.declined.add(current.driver_id)
        self.position += 1
        self.offered_at = now if self.state is DispatchState.OFFERING else None

    def expire_if_needed(self, now: datetime) -> None:
        """Перехід до наступного кандидата, якщо водій не відповів за 15 с."""
        while (
            self.state is DispatchState.OFFERING
            and self.offered_at is not None
            and now - self.offered_at >= OFFER_TIMEOUT
        ):
            self._next(self.offered_at + OFFER_TIMEOUT)

    def decline(self, driver_id: int, now: datetime) -> None:
        self.expire_if_needed(now)
        self._require_current(driver_id)
        self._next(now)

    def accept(self, driver_id: int, now: datetime) -> None:
        self.expire_if_needed(now)
        self._require_current(driver_id)
        self.accepted_driver = driver_id

    def _require_current(self, driver_id: int) -> None:
        current = self.current
        if current is None or current.driver_id != driver_id:
            raise DispatchError("Замовлення зараз не запропоноване цьому водієві")
