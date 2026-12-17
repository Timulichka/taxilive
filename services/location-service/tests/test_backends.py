import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.backends import (
    CHANNEL_PREFIX,
    KEY_PREFIX,
    MemoryBackend,
    RedisBackend,
    backend_from_env,
    decode,
    encode,
)
from app.domain import LocationUpdate, Point, TooFrequentUpdateError
from app.main import create_app

T0 = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
P = Point(50.4501, 30.5234)


class FakePubSub:
    def __init__(self, redis):
        self.redis = redis
        self.queue = None
        self.channels = set()
        self.closed = False

    async def subscribe(self, channel):
        self.queue = asyncio.Queue()
        self.loop = asyncio.get_running_loop()
        self.channels.add(channel)
        self.redis.subscribers.setdefault(channel, []).append(self)

    async def listen(self):
        yield {"type": "subscribe", "channel": next(iter(self.channels)), "data": 1}
        while True:
            yield await self.queue.get()

    def deliver(self, message):
        self.loop.call_soon_threadsafe(self.queue.put_nowait, message)

    async def unsubscribe(self, channel):
        self.channels.discard(channel)
        self.redis.subscribers[channel].remove(self)

    async def aclose(self):
        self.closed = True


class FakeRedis:
    """Мінімальна імітація redis.asyncio.Redis: get/set/publish/pubsub."""

    def __init__(self):
        self.data = {}
        self.subscribers = {}
        self.published = []
        self.closed = False

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value):
        self.data[key] = value

    async def publish(self, channel, message):
        self.published.append((channel, message))
        targets = list(self.subscribers.get(channel, []))
        for pubsub in targets:
            pubsub.deliver({"type": "message", "channel": channel, "data": message})
        return len(targets)

    def pubsub(self):
        return FakePubSub(self)

    async def aclose(self):
        self.closed = True


def test_encode_decode_roundtrip():
    update = LocationUpdate(7, P, T0)
    assert decode(encode(update)) == update
    assert decode(encode(update).encode()) == update


def test_redis_backend_stores_and_publishes():
    redis = FakeRedis()
    backend = RedisBackend(redis)

    async def scenario():
        assert await backend.last(7) is None
        await backend.update(7, P, T0)
        with pytest.raises(TooFrequentUpdateError):
            await backend.update(7, P, T0 + timedelta(milliseconds=200))
        return await backend.last(7)

    assert asyncio.run(scenario()) == LocationUpdate(7, P, T0)
    assert f"{KEY_PREFIX}7" in redis.data
    assert [channel for channel, _ in redis.published] == [f"{CHANNEL_PREFIX}7"]


def test_redis_backend_subscription_receives_updates():
    redis = FakeRedis()
    backend = RedisBackend(redis)

    async def scenario():
        async with backend.subscribe(7) as updates:
            await backend.update(7, P, T0)
            received = await asyncio.wait_for(anext(updates), timeout=1)
        await backend.close()
        return received

    assert asyncio.run(scenario()).point == P
    assert redis.subscribers[f"{CHANNEL_PREFIX}7"] == []
    assert redis.closed


def test_memory_backend_subscription_and_cleanup():
    backend = MemoryBackend()

    async def scenario():
        async with backend.subscribe(3) as updates:
            await backend.update(3, P, T0)
            received = await asyncio.wait_for(anext(updates), timeout=1)
        await backend.close()
        return received

    assert asyncio.run(scenario()).driver_id == 3
    assert backend._subscribers == {}


def test_backend_from_env(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    assert isinstance(backend_from_env(), MemoryBackend)
    monkeypatch.setenv("REDIS_URL", "redis://redis:6379/0")
    backend = backend_from_env()
    assert isinstance(backend, RedisBackend)
    asyncio.run(backend.close())


def test_two_replicas_share_state_through_redis():
    """Дві «репліки» сервісу з одним Redis: координату прийняла одна, пасажир на іншій."""
    redis = FakeRedis()
    clock = lambda: T0  # noqa: E731
    replica_a = TestClient(create_app(clock=clock, backend=RedisBackend(redis)))
    replica_b = TestClient(create_app(clock=clock, backend=RedisBackend(redis)))
    with replica_b.websocket_connect("/ws/drivers/9") as ws:
        assert ws.receive_json()["error"] == "unknown"
        resp = replica_a.post("/drivers/9/location", json={"lat": 50.45, "lon": 30.52})
        assert resp.status_code == 201
        assert ws.receive_json()["lat"] == 50.45
    assert replica_b.get("/drivers/9/location").json()["lat"] == 50.45


def test_lifespan_closes_backend():
    redis = FakeRedis()
    with TestClient(create_app(backend=RedisBackend(redis))) as client:
        assert client.get("/health").status_code == 200
    assert redis.closed
