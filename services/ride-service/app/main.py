"""REST API ride-service: замовлення, статуси поїздки, історія та оцінки."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.domain import (
    InvalidTransitionError,
    Point,
    RatingError,
    Ride,
    RideRepository,
    RideStatus,
    rate,
    transition,
)
from app.observability import setup_observability
from app.readiness import setup_readiness


class PointIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class RideCreate(BaseModel):
    passenger_id: int = Field(gt=0)
    pickup: PointIn
    dropoff: PointIn


class StatusChange(BaseModel):
    status: RideStatus
    driver_id: int | None = Field(default=None, gt=0)


class RatingIn(BaseModel):
    by: Literal["passenger", "driver"]
    score: int


class StatusEvent(BaseModel):
    status: RideStatus
    at: datetime


class RideOut(BaseModel):
    id: int
    passenger_id: int
    driver_id: int | None
    status: RideStatus
    pickup: PointIn
    dropoff: PointIn
    history: list[StatusEvent]
    passenger_rating: int | None
    driver_rating: int | None


def to_out(ride: Ride) -> RideOut:
    return RideOut(
        id=ride.id,
        passenger_id=ride.passenger_id,
        driver_id=ride.driver_id,
        status=ride.status,
        pickup=PointIn(lat=ride.pickup.lat, lon=ride.pickup.lon),
        dropoff=PointIn(lat=ride.dropoff.lat, lon=ride.dropoff.lon),
        history=[StatusEvent(status=s, at=t) for s, t in ride.history],
        passenger_rating=ride.passenger_rating,
        driver_rating=ride.driver_rating,
    )


def create_app(clock: Callable[[], datetime] | None = None) -> FastAPI:
    app = FastAPI(title="TaxiLive ride-service", version="0.1.0")
    setup_readiness(app)
    app.state.clock = clock or (lambda: datetime.now(UTC))
    app.state.rides = RideRepository()
    # Бізнес-метрики (етап 5): дашборд Grafana "TaxiLive" і SLO беруть їх з /metrics
    metrics = setup_observability(app, "ride-service")
    rides_created = metrics.counter("taxilive_rides_created_total", "Створені поїздки")
    status_changes = metrics.counter(
        "taxilive_ride_status_changes_total", "Зміни статусу поїздки", ("status",)
    )
    rides_active = metrics.gauge("taxilive_rides_active", "Активні поїздки")
    ratings = metrics.counter("taxilive_ride_ratings_total", "Оцінки поїздок", ("by", "score"))

    def get_ride(request: Request, ride_id: int) -> Ride:
        ride = request.app.state.rides.get(ride_id)
        if ride is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Поїздку не знайдено")
        return ride

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "ride-service"}

    @app.post("/rides", response_model=RideOut, status_code=201)
    def create_ride(body: RideCreate, request: Request) -> RideOut:
        repo: RideRepository = request.app.state.rides
        if repo.has_active_ride(body.passenger_id):
            raise HTTPException(status.HTTP_409_CONFLICT, "У пасажира вже є активна поїздка")
        ride = repo.create(
            body.passenger_id,
            Point(body.pickup.lat, body.pickup.lon),
            Point(body.dropoff.lat, body.dropoff.lon),
            request.app.state.clock(),
        )
        rides_created.inc()
        rides_active.set(len(repo.active()))
        return to_out(ride)

    @app.get("/rides", response_model=list[RideOut])
    def list_rides(request: Request, passenger_id: int | None = None) -> list[RideOut]:
        repo: RideRepository = request.app.state.rides
        rides = repo.history_for_passenger(passenger_id) if passenger_id else repo.active()
        return [to_out(r) for r in rides]

    @app.get("/rides/{ride_id}", response_model=RideOut)
    def read_ride(ride_id: int, request: Request) -> RideOut:
        return to_out(get_ride(request, ride_id))

    @app.post("/rides/{ride_id}/status", response_model=RideOut)
    def change_status(ride_id: int, body: StatusChange, request: Request) -> RideOut:
        ride = get_ride(request, ride_id)
        try:
            transition(ride, body.status, request.app.state.clock(), body.driver_id)
        except InvalidTransitionError as exc:
            raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
        status_changes.labels(ride.status.value).inc()
        rides_active.set(len(request.app.state.rides.active()))
        return to_out(ride)

    @app.post("/rides/{ride_id}/rating", response_model=RideOut)
    def rate_ride(ride_id: int, body: RatingIn, request: Request) -> RideOut:
        ride = get_ride(request, ride_id)
        try:
            rate(ride, body.by, body.score)
        except RatingError as exc:
            raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
        ratings.labels(body.by, str(body.score)).inc()
        return to_out(ride)

    return app


app = create_app()
