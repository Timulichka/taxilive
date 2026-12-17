"""Бізнес-логіка location-service: прийом GPS-координат водіїв і розрахунок ETA (FR-5, FR-6)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta

EARTH_RADIUS_KM = 6371.0088
AVERAGE_CITY_SPEED_KMH = 25.0  # середня швидкість у місті з урахуванням світлофорів
ROAD_FACTOR = 1.3  # дорога довша за пряму лінію приблизно на 30 %
MIN_UPDATE_INTERVAL = timedelta(seconds=1)  # захист від надто частих оновлень
STALE_AFTER = timedelta(seconds=15)  # водій передає координати кожні 3-5 с


class LocationError(Exception):
    pass


class InvalidCoordinatesError(LocationError):
    pass


class TooFrequentUpdateError(LocationError):
    pass


@dataclass(frozen=True)
class Point:
    lat: float
    lon: float


def validate_point(lat: float, lon: float) -> Point:
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise InvalidCoordinatesError(f"Некоректні координати: {lat}, {lon}")
    return Point(lat, lon)


def haversine_km(a: Point, b: Point) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a.lat, a.lon, b.lat, b.lon))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def eta_minutes(distance_km: float, speed_kmh: float = AVERAGE_CITY_SPEED_KMH) -> int:
    """Орієнтовний час прибуття в хвилинах (не менше 1 хв, округлення вгору)."""
    if distance_km < 0:
        raise ValueError("Відстань не може бути від'ємною")
    if speed_kmh <= 0:
        raise ValueError("Швидкість має бути додатною")
    if distance_km == 0:
        return 0
    minutes = distance_km * ROAD_FACTOR / speed_kmh * 60
    return max(1, math.ceil(minutes))


@dataclass(frozen=True)
class LocationUpdate:
    driver_id: int
    point: Point
    at: datetime


@dataclass
class LocationStore:
    """Останні відомі координати водіїв (на наступних етапах - Redis GEO + Pub/Sub)."""

    _last: dict[int, LocationUpdate] = field(default_factory=dict)

    def update(self, driver_id: int, point: Point, at: datetime) -> LocationUpdate:
        previous = self._last.get(driver_id)
        if previous is not None:
            if at <= previous.at:
                raise TooFrequentUpdateError("Застаріле оновлення координат")
            if at - previous.at < MIN_UPDATE_INTERVAL:
                raise TooFrequentUpdateError("Координати надсилаються надто часто")
        update = LocationUpdate(driver_id, point, at)
        self._last[driver_id] = update
        return update

    def last(self, driver_id: int) -> LocationUpdate | None:
        return self._last.get(driver_id)

    def is_stale(self, driver_id: int, now: datetime) -> bool:
        update = self._last.get(driver_id)
        return update is None or now - update.at > STALE_AFTER
