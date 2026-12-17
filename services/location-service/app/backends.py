"""Сховище останніх координат і розсилка оновлень підписникам WebSocket.

- ``MemoryBackend`` - у пам'яті процесу (локальний запуск, тести, одна репліка);
- ``RedisBackend`` - Redis: останні координати зберігаються за ключем, а кожне оновлення
  публікується в канал Pub/Sub. Тому координату, отриману будь-якою реплікою сервісу,
  отримують пасажири, підключені до будь-якої іншої репліки, і сервіс можна вільно
  масштабувати горизонтально (етап 3, HPA у Kubernetes).

Вибір бекенда: змінна оточення ``REDIS_URL`` (наприклад, ``redis://redis:6379/0``).
"""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from datetime import datetime
from typing import Any, Protocol

from app.domain import LocationStore, LocationUpdate, Point, check_update

KEY_PREFIX = "taxilive:location:last:"
CHANNEL_PREFIX = "taxilive:location:updates:"


def encode(update: LocationUpdate) -> str:
    return json.dumps(
        {
            "driver_id": update.driver_id,
            "lat": update.point.lat,
            "lon": update.point.lon,
            "at": update.at.isoformat(),
        }
    )


def decode(raw: str | bytes) -> LocationUpdate:
    data = json.loads(raw)
    return LocationUpdate(
        driver_id=int(data["driver_id"]),
        point=Point(float(data["lat"]), float(data["lon"])),
        at=datetime.fromisoformat(data["at"]),
    )


class LocationBackend(Protocol):
    async def update(self, driver_id: int, point: Point, at: datetime) -> LocationUpdate: ...

    async def last(self, driver_id: int) -> LocationUpdate | None: ...

    def subscribe(
        self, driver_id: int
    ) -> AbstractAsyncContextManager[AsyncIterator[LocationUpdate]]: ...

    async def close(self) -> None: ...


class MemoryBackend:
    """Стан і підписки в межах одного процесу."""

    def __init__(self) -> None:
        self.store = LocationStore()
        self._subscribers: dict[int, set[tuple[asyncio.AbstractEventLoop, asyncio.Queue]]] = {}

    async def update(self, driver_id: int, point: Point, at: datetime) -> LocationUpdate:
        update = self.store.update(driver_id, point, at)
        for loop, queue in list(self._subscribers.get(driver_id, ())):
            loop.call_soon_threadsafe(queue.put_nowait, update)
        return update

    async def last(self, driver_id: int) -> LocationUpdate | None:
        return self.store.last(driver_id)

    @asynccontextmanager
    async def subscribe(self, driver_id: int) -> AsyncIterator[AsyncIterator[LocationUpdate]]:
        queue: asyncio.Queue[LocationUpdate] = asyncio.Queue()
        entry = (asyncio.get_running_loop(), queue)
        self._subscribers.setdefault(driver_id, set()).add(entry)

        async def stream() -> AsyncIterator[LocationUpdate]:
            while True:
                yield await queue.get()

        try:
            yield stream()
        finally:
            subscribers = self._subscribers.get(driver_id, set())
            subscribers.discard(entry)
            if not subscribers:
                self._subscribers.pop(driver_id, None)

    async def close(self) -> None:
        self._subscribers.clear()


class RedisBackend:
    """Спільний стан усіх реплік: ключ з останньою координатою і канал Pub/Sub на водія."""

    def __init__(self, client: Any) -> None:
        self.client = client

    @classmethod
    def from_url(cls, url: str) -> RedisBackend:
        import redis.asyncio as aioredis

        return cls(aioredis.from_url(url, decode_responses=True))

    async def update(self, driver_id: int, point: Point, at: datetime) -> LocationUpdate:
        check_update(await self.last(driver_id), at)
        update = LocationUpdate(driver_id, point, at)
        payload = encode(update)
        await self.client.set(f"{KEY_PREFIX}{driver_id}", payload)
        await self.client.publish(f"{CHANNEL_PREFIX}{driver_id}", payload)
        return update

    async def last(self, driver_id: int) -> LocationUpdate | None:
        raw = await self.client.get(f"{KEY_PREFIX}{driver_id}")
        return None if raw is None else decode(raw)

    @asynccontextmanager
    async def subscribe(self, driver_id: int) -> AsyncIterator[AsyncIterator[LocationUpdate]]:
        channel = f"{CHANNEL_PREFIX}{driver_id}"
        pubsub = self.client.pubsub()
        await pubsub.subscribe(channel)

        async def stream() -> AsyncIterator[LocationUpdate]:
            async for message in pubsub.listen():
                if message.get("type") == "message":
                    yield decode(message["data"])

        try:
            yield stream()
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.aclose()

    async def close(self) -> None:
        await self.client.aclose()


def backend_from_env() -> LocationBackend:
    url = os.environ.get("REDIS_URL", "").strip()
    return RedisBackend.from_url(url) if url else MemoryBackend()
