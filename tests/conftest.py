"""Спільні фікстури тестів TaxiLive.

Тести звертаються до працюючого стенду через шлюз фронтенду (nginx, префікс /api/<сервіс>/):
  TAXILIVE_URL   базова адреса, типово http://localhost:8080 (docker compose)
  TAXILIVE_HOST  необов'язковий заголовок Host (Ingress за адресою 127.0.0.1)
"""

from __future__ import annotations

import os
import random
from collections.abc import Iterator

import httpx
import pytest

BASE_URL = os.environ.get("TAXILIVE_URL", "http://localhost:8080")
HOST = os.environ.get("TAXILIVE_HOST")

# Сервіси зберігають частину стану в пам'яті, тому кожен тест працює з власними
# випадковими ідентифікаторами та точками на карті і не залежить від попередніх запусків.
_rng = random.SystemRandom()


@pytest.fixture(scope="session")
def client() -> Iterator[httpx.Client]:
    headers = {"Host": HOST} if HOST else {}
    with httpx.Client(base_url=BASE_URL, headers=headers, timeout=10.0) as c:
        yield c


@pytest.fixture
def new_id() -> int:
    """Ідентифікатор пасажира або водія, якого ще немає на стенді."""
    return _rng.randint(10**6, 2 * 10**9)


@pytest.fixture
def local_phone() -> str:
    """Український номер у локальному форматі 0XXXXXXXXX."""
    return f"067{_rng.randint(0, 9_999_999):07d}"


@pytest.fixture
def point() -> dict[str, float]:
    """Випадкова точка в межах України: поруч не буде водіїв з інших тестів."""
    return {"lat": round(_rng.uniform(46.0, 51.5), 5), "lon": round(_rng.uniform(23.0, 39.0), 5)}
