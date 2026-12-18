"""REST API dispatch-service: доступність водіїв і підбір водія для поїздки."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

from fastapi import FastAPI, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.domain import (
    SEARCH_RADIUS_KM,
    DispatchError,
    DispatchSession,
    DispatchState,
    Driver,
    Point,
    find_candidates,
)
from app.observability import setup_observability
from app.readiness import setup_readiness


class Availability(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    available: bool = True


class DispatchRequest(BaseModel):
    ride_id: int = Field(gt=0)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class DriverAction(BaseModel):
    driver_id: int = Field(gt=0)


class CandidateOut(BaseModel):
    driver_id: int
    distance_km: float


class DispatchOut(BaseModel):
    ride_id: int
    state: DispatchState
    offered_to: CandidateOut | None
    accepted_driver: int | None
    candidates: list[CandidateOut]


def to_out(session: DispatchSession) -> DispatchOut:
    current = session.current
    return DispatchOut(
        ride_id=session.ride_id,
        state=session.state,
        offered_to=CandidateOut(**current.__dict__) if current else None,
        accepted_driver=session.accepted_driver,
        candidates=[CandidateOut(**c.__dict__) for c in session.candidates],
    )


def create_app(clock: Callable[[], datetime] | None = None) -> FastAPI:
    app = FastAPI(title="TaxiLive dispatch-service", version="0.1.0")
    setup_readiness(app)
    app.state.clock = clock or (lambda: datetime.now(UTC))
    app.state.drivers: dict[int, Driver] = {}
    app.state.sessions: dict[int, DispatchSession] = {}
    # Бізнес-метрики (етап 5)
    metrics = setup_observability(app, "dispatch-service")
    dispatches = metrics.counter(
        "taxilive_dispatch_requests_total", "Запущені підбори водія", ("found",)
    )
    answers = metrics.counter("taxilive_dispatch_answers_total", "Відповіді водіїв", ("result",))
    drivers_free = metrics.gauge("taxilive_drivers_available", "Вільні водії")

    def count_free(request: Request) -> None:
        drivers_free.set(sum(1 for d in request.app.state.drivers.values() if d.available))

    def get_session(request: Request, ride_id: int) -> DispatchSession:
        session = request.app.state.sessions.get(ride_id)
        if session is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Сесію підбору не знайдено")
        session.expire_if_needed(request.app.state.clock())
        return session

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "dispatch-service"}

    @app.put("/drivers/{driver_id}/availability", status_code=204)
    def set_availability(driver_id: int, body: Availability, request: Request) -> None:
        request.app.state.drivers[driver_id] = Driver(
            driver_id, Point(body.lat, body.lon), body.available
        )
        count_free(request)

    @app.post("/dispatch", response_model=DispatchOut, status_code=201)
    def start_dispatch(body: DispatchRequest, request: Request) -> DispatchOut:
        drivers = list(request.app.state.drivers.values())
        candidates = find_candidates(drivers, Point(body.lat, body.lon), SEARCH_RADIUS_KM)
        session = DispatchSession(body.ride_id, candidates, request.app.state.clock())
        request.app.state.sessions[body.ride_id] = session
        dispatches.labels("yes" if candidates else "no").inc()
        return to_out(session)

    @app.get("/dispatch/{ride_id}", response_model=DispatchOut)
    def read_dispatch(ride_id: int, request: Request) -> DispatchOut:
        return to_out(get_session(request, ride_id))

    @app.post("/dispatch/{ride_id}/decline", response_model=DispatchOut)
    def decline(ride_id: int, body: DriverAction, request: Request) -> DispatchOut:
        session = get_session(request, ride_id)
        try:
            session.decline(body.driver_id, request.app.state.clock())
        except DispatchError as exc:
            raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
        answers.labels("declined").inc()
        return to_out(session)

    @app.post("/dispatch/{ride_id}/accept", response_model=DispatchOut)
    def accept(ride_id: int, body: DriverAction, request: Request) -> DispatchOut:
        session = get_session(request, ride_id)
        try:
            session.accept(body.driver_id, request.app.state.clock())
        except DispatchError as exc:
            raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
        driver = request.app.state.drivers.get(body.driver_id)
        if driver is not None:
            driver.available = False
        answers.labels("accepted").inc()
        count_free(request)
        return to_out(session)

    return app


app = create_app()
