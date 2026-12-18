"""Спостережуваність сервісу (етап 5): метрики Prometheus, структуровані логи, трейси.

- ``GET /metrics`` віддає метрики у форматі Prometheus: кількість і тривалість HTTP-запитів
  за маршрутом (шаблоном шляху, а не конкретним URL) і кодом відповіді, плюс бізнес-метрики
  сервісу, які він реєструє сам (``Counter``/``Gauge`` з цього модуля).
- Логи пишуться в stdout одним JSON-об'єктом на рядок (Loki/Promtail розбирають їх без regex);
  у кожному записі запиту є ``trace_id``, якщо увімкнено трейсинг.
- Трейси OpenTelemetry надсилаються за OTLP/HTTP лише тоді, коли задано змінну
  ``OTEL_EXPORTER_OTLP_ENDPOINT`` (у кластері це колектор Jaeger). Без неї (тести, локальний
  запуск) трейсинг вимкнений і залежність від колектора не виникає.
Модуль однаковий для всіх Python-сервісів TaxiLive.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import time
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

# Маршрути, які не потрапляють у метрики запитів і логи (службові перевірки та сам /metrics)
SKIP_PATHS = {"/metrics", "/health", "/ready"}
BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.3, 0.5, 1.0, 2.5)


class JsonFormatter(logging.Formatter):
    def __init__(self, service: str) -> None:
        super().__init__()
        self.service = service

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname.lower(),
            "service": self.service,
            "msg": record.getMessage(),
        }
        entry.update(getattr(record, "fields", {}))
        if record.exc_info:
            entry["exc"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False)


def setup_logging(service: str) -> logging.Logger:
    logger = logging.getLogger(f"taxilive.{service}")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter(service))
        logger.addHandler(handler)
        logger.setLevel(os.environ.get("LOG_LEVEL", "INFO").upper())
        logger.propagate = False
    return logger


def setup_tracing(service: str, exporter: object | None = None):
    """Трейсер OpenTelemetry або None, якщо трейсинг не налаштовано.

    ``exporter`` передають тести (InMemorySpanExporter); у кластері експортер OTLP/HTTP
    налаштовується стандартними змінними OTEL_EXPORTER_OTLP_*.
    """
    if exporter is None and not os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return None
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor

    provider = TracerProvider(resource=Resource.create({"service.name": service}))
    if exporter is None:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    else:
        provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider.get_tracer(service)


class Metrics:
    """Метрики одного екземпляра застосунку (окремий реєстр, тож тести не заважають одне одному)."""

    def __init__(self, service: str) -> None:
        self.service = service
        self.registry = CollectorRegistry()
        self.requests = Counter(
            "http_requests_total",
            "Кількість HTTP-запитів",
            ["service", "method", "route", "status"],
            registry=self.registry,
        )
        self.latency = Histogram(
            "http_request_duration_seconds",
            "Тривалість обробки HTTP-запиту",
            ["service", "method", "route"],
            buckets=BUCKETS,
            registry=self.registry,
        )
        self.in_progress = Gauge(
            "http_requests_in_progress",
            "Запити, що обробляються зараз",
            ["service"],
            registry=self.registry,
        )

    def counter(self, name: str, doc: str, labels: tuple[str, ...] = ()) -> Counter:
        return Counter(name, doc, list(labels), registry=self.registry)

    def gauge(self, name: str, doc: str, labels: tuple[str, ...] = ()) -> Gauge:
        return Gauge(name, doc, list(labels), registry=self.registry)


def _route_of(request: Request) -> str:
    route = request.scope.get("route")
    return getattr(route, "path", None) or "unmatched"


def setup_observability(app: FastAPI, service: str, span_exporter: object | None = None) -> Metrics:
    metrics = Metrics(service)
    logger = setup_logging(service)
    tracer = setup_tracing(service, span_exporter)
    app.state.metrics = metrics
    app.state.logger = logger

    @app.middleware("http")
    async def observe(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        path = request.url.path
        if path in SKIP_PATHS:
            return await call_next(request)
        started = time.perf_counter()
        span = None
        if tracer is not None:
            from opentelemetry import trace
            from opentelemetry.propagate import extract

            span = tracer.start_span(
                f"{request.method} {path}",
                context=extract(dict(request.headers)),
                kind=trace.SpanKind.SERVER,
            )
        metrics.in_progress.labels(service).inc()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            metrics.in_progress.labels(service).dec()
            elapsed = time.perf_counter() - started
            route = _route_of(request)
            metrics.requests.labels(service, request.method, route, str(status_code)).inc()
            metrics.latency.labels(service, request.method, route).observe(elapsed)
            fields = {
                "method": request.method,
                "route": route,
                "status": status_code,
                "duration_ms": round(elapsed * 1000, 2),
            }
            if span is not None:
                span.update_name(f"{request.method} {route}")
                span.set_attribute("http.request.method", request.method)
                span.set_attribute("http.route", route)
                span.set_attribute("http.response.status_code", status_code)
                fields["trace_id"] = format(span.get_span_context().trace_id, "032x")
                span.end()
            level = logging.ERROR if status_code >= 500 else logging.INFO
            logger.log(level, "request", extra={"fields": fields})

    @app.get("/metrics", include_in_schema=False)
    def prometheus_metrics() -> Response:
        return Response(generate_latest(metrics.registry), media_type=CONTENT_TYPE_LATEST)

    return metrics
