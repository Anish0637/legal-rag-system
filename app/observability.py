"""Observability helpers for metrics and tracing."""
from __future__ import annotations

import time
from typing import Callable

from fastapi import FastAPI, Request, Response
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter, SimpleSpanProcessor
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from app.config.settings import settings

HTTP_REQUESTS_TOTAL = Counter(
    "legal_rag_http_requests_total",
    "Total HTTP requests processed by the API.",
    ["method", "path", "status_code"],
)
HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "legal_rag_http_request_duration_seconds",
    "Duration of HTTP requests.",
    ["method", "path"],
)
QUERY_REQUESTS_TOTAL = Counter(
    "legal_rag_query_requests_total",
    "Total query requests processed by the agent.",
    ["route", "outcome"],
)
QUERY_RETRIEVED_DOCUMENTS = Histogram(
    "legal_rag_query_retrieved_documents",
    "Number of documents retrieved per query.",
    buckets=(0, 1, 2, 3, 5, 10, 20),
)
QUERY_CONFIDENCE_SCORE = Histogram(
    "legal_rag_query_confidence_score",
    "Confidence score distribution for query responses.",
    buckets=(0.0, 0.2, 0.4, 0.6, 0.8, 1.0),
)
QUERY_FALLBACK_TOTAL = Counter(
    "legal_rag_query_fallback_total",
    "Count of queries that ended in fallback or escalation.",
    ["reason"],
)

_tracing_initialized = False


def get_tracer(name: str):
    """Return an OpenTelemetry tracer."""
    return trace.get_tracer(name)


def configure_tracing() -> None:
    """Configure OpenTelemetry tracing once."""
    global _tracing_initialized
    if _tracing_initialized or not settings.ENABLE_TRACING:
        return

    resource = Resource.create({"service.name": settings.OTEL_SERVICE_NAME})
    provider = TracerProvider(resource=resource)

    if settings.OTEL_EXPORTER_OTLP_ENDPOINT:
        exporter = OTLPSpanExporter(endpoint=settings.OTEL_EXPORTER_OTLP_ENDPOINT)
        provider.add_span_processor(BatchSpanProcessor(exporter))
    elif settings.OTEL_CONSOLE_EXPORT:
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))

    trace.set_tracer_provider(provider)
    HTTPXClientInstrumentor().instrument()
    _tracing_initialized = True


def instrument_app(app: FastAPI) -> None:
    """Attach tracing and metrics middleware to the FastAPI app."""
    configure_tracing()
    if settings.ENABLE_TRACING:
        FastAPIInstrumentor.instrument_app(app)

    @app.middleware("http")
    async def metrics_middleware(request: Request, call_next: Callable) -> Response:
        start = time.perf_counter()
        path = request.url.path
        method = request.method
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            duration = time.perf_counter() - start
            HTTP_REQUESTS_TOTAL.labels(method=method, path=path, status_code=str(status_code)).inc()
            HTTP_REQUEST_DURATION_SECONDS.labels(method=method, path=path).observe(duration)


def metrics_response() -> Response:
    """Render Prometheus metrics output."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)