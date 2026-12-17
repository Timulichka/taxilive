"""REST/WebSocket API location-service: координати водіїв і ETA для пасажира."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel

from app.domain import (
    InvalidCoordinatesError,
    LocationStore,
    LocationUpdate,
    TooFrequentUpdateError,
    eta_minutes,
    haversine_km,
    validate_point,
)
from app.readiness import setup_readiness


class LocationIn(BaseModel):
    lat: float
    lon: float
    at: datetime | None = None


class LocationOut(BaseModel):
    driver_id: int
    lat: float
    lon: float
    at: datetime
    stale: bool


class EtaOut(BaseModel):
    driver_id: int
    distance_km: float
    eta_min: int


def create_app(clock: Callable[[], datetime] | None = None) -> FastAPI:
    app = FastAPI(title="TaxiLive location-service", version="0.1.0")
    setup_readiness(app)
    app.state.clock = clock or (lambda: datetime.now(UTC))
    app.state.store = LocationStore()

    def to_out(update: LocationUpdate, now: datetime) -> LocationOut:
        return LocationOut(
            driver_id=update.driver_id,
            lat=update.point.lat,
            lon=update.point.lon,
            at=update.at,
            stale=app.state.store.is_stale(update.driver_id, now),
        )

    def last_or_404(driver_id: int) -> LocationUpdate:
        update = app.state.store.last(driver_id)
        if update is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Координати водія невідомі")
        return update

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "location-service"}

    @app.post("/drivers/{driver_id}/location", response_model=LocationOut, status_code=201)
    def publish(driver_id: int, body: LocationIn, request: Request) -> LocationOut:
        now = request.app.state.clock()
        try:
            point = validate_point(body.lat, body.lon)
            update = app.state.store.update(driver_id, point, body.at or now)
        except InvalidCoordinatesError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
        except TooFrequentUpdateError as exc:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, str(exc)) from exc
        return to_out(update, now)

    @app.get("/drivers/{driver_id}/location", response_model=LocationOut)
    def read_location(driver_id: int, request: Request) -> LocationOut:
        return to_out(last_or_404(driver_id), request.app.state.clock())

    @app.get("/eta", response_model=EtaOut)
    def eta(
        driver_id: int,
        lat: float = Query(ge=-90, le=90),
        lon: float = Query(ge=-180, le=180),
    ) -> EtaOut:
        update = last_or_404(driver_id)
        distance = haversine_km(update.point, validate_point(lat, lon))
        return EtaOut(
            driver_id=driver_id, distance_km=round(distance, 2), eta_min=eta_minutes(distance)
        )

    @app.websocket("/ws/drivers/{driver_id}")
    async def track(websocket: WebSocket, driver_id: int) -> None:
        """MVP-трекінг: остання позиція водія у відповідь на кожне повідомлення клієнта.

        На етапі масштабування замінюється на push-розсилку через Redis Pub/Sub.
        """
        await websocket.accept()
        try:
            while True:
                update = app.state.store.last(driver_id)
                if update is None:
                    await websocket.send_json({"driver_id": driver_id, "error": "unknown"})
                else:
                    out = to_out(update, app.state.clock())
                    await websocket.send_json(out.model_dump(mode="json"))
                await websocket.receive_text()
        except WebSocketDisconnect:
            return

    return app


app = create_app()
