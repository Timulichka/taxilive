"""REST/WebSocket API location-service: координати водіїв і ETA для пасажира."""

from __future__ import annotations

import asyncio
import contextlib
import socket
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel

from app.backends import LocationBackend, backend_from_env
from app.domain import (
    InvalidCoordinatesError,
    LocationUpdate,
    TooFrequentUpdateError,
    eta_minutes,
    haversine_km,
    is_stale,
    validate_point,
)
from app.observability import setup_observability
from app.readiness import setup_readiness

# Ім'я Pod у Kubernetes (або контейнера в Docker): показує, яка репліка обробила запит
SERVED_BY = socket.gethostname()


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


def create_app(
    clock: Callable[[], datetime] | None = None,
    backend: LocationBackend | None = None,
) -> FastAPI:
    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        yield
        await app.state.backend.close()

    app = FastAPI(title="TaxiLive location-service", version="0.1.0", lifespan=lifespan)
    setup_readiness(app)
    app.state.clock = clock or (lambda: datetime.now(UTC))
    app.state.backend = backend or backend_from_env()
    # Бізнес-метрики (етап 5)
    metrics = setup_observability(app, "location-service")
    updates_total = metrics.counter("taxilive_location_updates_total", "Прийняті координати водіїв")
    eta_total = metrics.counter("taxilive_eta_requests_total", "Розраховані ETA")
    tracking = metrics.gauge(
        "taxilive_tracking_connections", "Активні WebSocket-підключення трекінгу"
    )

    @app.middleware("http")
    async def served_by(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Served-By"] = SERVED_BY
        return response

    def to_out(update: LocationUpdate, now: datetime) -> LocationOut:
        return LocationOut(
            driver_id=update.driver_id,
            lat=update.point.lat,
            lon=update.point.lon,
            at=update.at,
            stale=is_stale(update, now),
        )

    async def last_or_404(driver_id: int) -> LocationUpdate:
        update = await app.state.backend.last(driver_id)
        if update is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Координати водія невідомі")
        return update

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "location-service"}

    @app.post("/drivers/{driver_id}/location", response_model=LocationOut, status_code=201)
    async def publish(driver_id: int, body: LocationIn, request: Request) -> LocationOut:
        now = request.app.state.clock()
        try:
            point = validate_point(body.lat, body.lon)
            update = await app.state.backend.update(driver_id, point, body.at or now)
        except InvalidCoordinatesError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
        except TooFrequentUpdateError as exc:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, str(exc)) from exc
        updates_total.inc()
        return to_out(update, now)

    @app.get("/drivers/{driver_id}/location", response_model=LocationOut)
    async def read_location(driver_id: int, request: Request) -> LocationOut:
        return to_out(await last_or_404(driver_id), request.app.state.clock())

    @app.get("/eta", response_model=EtaOut)
    async def eta(
        driver_id: int,
        lat: float = Query(ge=-90, le=90),
        lon: float = Query(ge=-180, le=180),
    ) -> EtaOut:
        update = await last_or_404(driver_id)
        distance = haversine_km(update.point, validate_point(lat, lon))
        eta_total.inc()
        return EtaOut(
            driver_id=driver_id, distance_km=round(distance, 2), eta_min=eta_minutes(distance)
        )

    @app.websocket("/ws/drivers/{driver_id}")
    async def track(websocket: WebSocket, driver_id: int) -> None:
        """Трекінг водія: поточна позиція одразу після підключення, далі push-розсилка.

        Кожне нове оновлення координат надходить через бекенд (у Kubernetes - Redis Pub/Sub),
        тому пасажир отримує його незалежно від того, яка репліка прийняла координату.
        Будь-яке повідомлення клієнта - запит поточної позиції (сумісність з MVP).
        """
        backend: LocationBackend = app.state.backend
        send_lock = asyncio.Lock()

        async def send(update: LocationUpdate | None) -> None:
            if update is None:
                payload = {"driver_id": driver_id, "error": "unknown"}
            else:
                payload = to_out(update, app.state.clock()).model_dump(mode="json")
            async with send_lock:
                await websocket.send_json(payload)

        await websocket.accept()
        tracking.inc()
        async with backend.subscribe(driver_id) as updates:

            async def push() -> None:
                # Клієнт міг відключитися посеред надсилання: тоді просто завершуємо розсилку
                with contextlib.suppress(WebSocketDisconnect, RuntimeError):
                    async for update in updates:
                        await send(update)

            pusher = asyncio.create_task(push())
            try:
                await send(await backend.last(driver_id))
                while True:
                    await websocket.receive_text()
                    await send(await backend.last(driver_id))
            except WebSocketDisconnect:
                pass
            finally:
                tracking.dec()
                pusher.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await pusher

    return app


app = create_app()
