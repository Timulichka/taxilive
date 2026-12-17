"""Перевірка готовності сервісу (readiness) до обробки запитів.

Залежності задаються змінною оточення DEPENDENCIES у форматі ``назва=хост:порт``
через кому, наприклад ``postgres=postgres:5432,kafka=kafka:9092``. Для кожної
залежності виконується TCP-з'єднання; якщо хоча б одна недоступна, /ready
повертає 503. Без змінної сервіс вважається готовим (локальний запуск, тести).
"""

from __future__ import annotations

import os
import socket
from collections.abc import Callable

from fastapi import APIRouter, FastAPI, Request, Response
from pydantic import BaseModel

Probe = Callable[[str, int], bool]


class ReadyOut(BaseModel):
    status: str
    checks: dict[str, str]


def parse_dependencies(raw: str) -> dict[str, tuple[str, int]]:
    deps: dict[str, tuple[str, int]] = {}
    for item in (part.strip() for part in raw.split(",")):
        if not item:
            continue
        name, _, address = item.partition("=")
        host, _, port = address.rpartition(":")
        if not name.strip() or not host.strip() or not port.isdigit():
            raise ValueError(f"Некоректний опис залежності: {item!r}")
        deps[name.strip()] = (host.strip(), int(port))
    return deps


def tcp_probe(host: str, port: int, timeout: float = 1.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


router = APIRouter()


@router.get("/ready", response_model=ReadyOut, responses={503: {"model": ReadyOut}})
def ready(request: Request, response: Response) -> ReadyOut:
    probe: Probe = request.app.state.probe
    checks = {
        name: "ok" if probe(host, port) else "unavailable"
        for name, (host, port) in request.app.state.dependencies.items()
    }
    is_ready = all(result == "ok" for result in checks.values())
    if not is_ready:
        response.status_code = 503
    return ReadyOut(status="ready" if is_ready else "not_ready", checks=checks)


def setup_readiness(app: FastAPI, probe: Probe = tcp_probe) -> None:
    app.state.dependencies = parse_dependencies(os.environ.get("DEPENDENCIES", ""))
    app.state.probe = probe
    app.include_router(router)
