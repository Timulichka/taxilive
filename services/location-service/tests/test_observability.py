"""Спостережуваність (етап 5): /metrics, трейси OpenTelemetry, JSON-логи."""

import json
import logging

from fastapi import FastAPI
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app.main import create_app
from app.observability import JsonFormatter, setup_observability

TRACEPARENT = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01"


def test_metrics_endpoint():
    client = TestClient(create_app())
    client.get("/health")
    client.get("/no-such-route")
    body = client.get("/metrics").text
    # запит без маршруту врахований з кодом 404, службові /health і /metrics - ні
    assert 'route="unmatched"' in body and 'status="404"' in body
    assert 'route="/health"' not in body
    assert "http_request_duration_seconds_bucket" in body
    # бізнес-метрики сервісу зареєстровані
    assert "taxilive_" in body


def test_spans_follow_traceparent():
    exporter = InMemorySpanExporter()
    app = FastAPI()
    setup_observability(app, "test-service", span_exporter=exporter)

    @app.get("/items/{item_id}")
    def item(item_id: int) -> dict[str, int]:
        return {"id": item_id}

    resp = TestClient(app).get("/items/7", headers={"traceparent": TRACEPARENT})
    assert resp.status_code == 200
    (span,) = exporter.get_finished_spans()
    assert span.name == "GET /items/{item_id}"
    assert span.attributes["http.route"] == "/items/{item_id}"
    assert span.attributes["http.response.status_code"] == 200
    assert format(span.context.trace_id, "032x") == TRACEPARENT.split("-")[1]


def test_json_log_line():
    record = logging.LogRecord("x", logging.INFO, __file__, 1, "request", None, None)
    record.fields = {"route": "/rides", "status": 201}
    entry = json.loads(JsonFormatter("svc").format(record))
    assert entry["service"] == "svc" and entry["level"] == "info"
    assert entry["route"] == "/rides" and entry["status"] == 201
