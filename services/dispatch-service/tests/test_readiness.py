import socket

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.readiness import parse_dependencies, tcp_probe


def test_parse_dependencies():
    deps = parse_dependencies(" postgres=postgres:5432, kafka=kafka:9092 ,")
    assert deps == {"postgres": ("postgres", 5432), "kafka": ("kafka", 9092)}
    assert parse_dependencies("") == {}


@pytest.mark.parametrize("raw", ["postgres", "postgres=postgres", "=host:1", "redis=redis:port"])
def test_parse_dependencies_rejects_invalid(raw):
    with pytest.raises(ValueError):
        parse_dependencies(raw)


def test_tcp_probe_open_and_closed_port():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        port = server.getsockname()[1]
        assert tcp_probe("127.0.0.1", port) is True
    assert tcp_probe("127.0.0.1", port, timeout=0.2) is False


def test_ready_without_dependencies(monkeypatch):
    monkeypatch.delenv("DEPENDENCIES", raising=False)
    response = TestClient(create_app()).get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "checks": {}}


def test_ready_reports_unavailable_dependency(monkeypatch):
    monkeypatch.setenv("DEPENDENCIES", "db=db:5432,cache=cache:6379")
    app = create_app()
    app.state.probe = lambda host, port: host == "db"
    response = TestClient(app).get("/ready")
    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"db": "ok", "cache": "unavailable"},
    }
