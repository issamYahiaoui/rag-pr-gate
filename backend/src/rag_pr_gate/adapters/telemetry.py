"""OpenTelemetry wiring: traces, metrics and logs over OTLP, off unless an endpoint is set.

Pydantic AI emits the GenAI spans (`invoke_agent`, `chat {model}`, `execute_tool {tool}`) and
token metrics itself; this module only installs providers and adds what no SDK produces:
retrieval latency, time to first token, and eval results as `gen_ai.evaluation.result` events.
Prompts and completions are not recorded (`include_content=False`).
"""

from __future__ import annotations

import json
import logging
import os
import socket
import time
from collections.abc import Generator
from contextlib import contextmanager
from urllib.parse import urlparse

from opentelemetry import _logs, metrics, trace
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from pydantic_ai import Agent
from pydantic_ai.embeddings import Embedder
from pydantic_ai.models.instrumented import InstrumentationSettings

SERVICE = "rag-pr-gate"
SEMCONV_GENAI_VERSION = "0.1.0"

_meter = metrics.get_meter(SERVICE)
retrieval_duration = _meter.create_histogram(
    "gatekeeper.retrieval.duration", unit="s", description="Retriever latency per query"
)
time_to_first_token = _meter.create_histogram(
    "gen_ai.server.time_to_first_token", unit="s", description="Chat request to first text delta"
)


def enabled() -> bool:
    """True when an OTLP endpoint is configured and its host resolves.

    Compose always sets the endpoint to the `lgtm` service; that host only exists when the
    `obs` profile is up, so telemetry stays off otherwise.
    """
    endpoint = os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "")
    host = urlparse(endpoint).hostname
    if not host:
        return False
    try:
        socket.getaddrinfo(host, None)
    except OSError:
        return False
    return True


def setup() -> bool:
    """Install OTLP providers when `OTEL_EXPORTER_OTLP_ENDPOINT` is set. Returns whether it did."""
    _configure_logging()
    if not enabled():
        return False
    resource = Resource.create(
        {"service.name": SERVICE, "gen_ai.semconv.version": SEMCONV_GENAI_VERSION}
    )
    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(tracer_provider)
    meter_provider = MeterProvider(
        resource=resource, metric_readers=[PeriodicExportingMetricReader(OTLPMetricExporter())]
    )
    metrics.set_meter_provider(meter_provider)
    logger_provider = LoggerProvider(resource=resource)
    logger_provider.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter()))
    _logs.set_logger_provider(logger_provider)
    settings = InstrumentationSettings(
        include_content=False,
        tracer_provider=tracer_provider,
        meter_provider=meter_provider,
    )
    Agent.instrument_all(settings)
    Embedder.instrument_all(settings)
    return True


def shutdown() -> None:
    for provider in (trace.get_tracer_provider(), metrics.get_meter_provider()):
        stop = getattr(provider, "shutdown", None)
        if callable(stop):
            stop()
    stop_logs = getattr(_logs.get_logger_provider(), "shutdown", None)
    if callable(stop_logs):
        stop_logs()


class JsonFormatter(logging.Formatter):
    """One JSON object per line, carrying the active trace id."""

    def format(self, record: logging.LogRecord) -> str:
        ctx = trace.get_current_span().get_span_context()
        entry: dict[str, object] = {
            "ts": round(record.created, 3),
            "level": record.levelname.lower(),
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if ctx.is_valid:
            entry["trace_id"] = format(ctx.trace_id, "032x")
            entry["span_id"] = format(ctx.span_id, "016x")
        return json.dumps(entry)


def _configure_logging() -> None:
    root = logging.getLogger()
    if any(isinstance(h.formatter, JsonFormatter) for h in root.handlers):
        return
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root.addHandler(handler)
    root.setLevel(os.environ.get("GATE_LOG_LEVEL", "INFO"))


@contextmanager
def timed_retrieval(retriever: str) -> Generator[None]:
    started = time.perf_counter()
    try:
        yield
    finally:
        retrieval_duration.record(
            time.perf_counter() - started, {"gatekeeper.retriever": retriever}
        )


def emit_evaluation(metric: str, score: float, retriever: str, commit: str) -> None:
    """One `gen_ai.evaluation.result` event per metric, with the git commit attached."""
    _logs.get_logger(SERVICE).emit(
        event_name="gen_ai.evaluation.result",
        attributes={
            "gen_ai.evaluation.name": metric,
            "gen_ai.evaluation.score.value": score,
            "gatekeeper.retriever": retriever,
            "vcs.ref.head.revision": commit,
        },
    )
