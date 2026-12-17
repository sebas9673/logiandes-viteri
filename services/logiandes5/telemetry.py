"""OpenTelemetry and W3C context propagation for the order flow."""

from collections.abc import Mapping
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import logging
import os

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

TRACER = trace.get_tracer("logiandes5")
PROPAGATOR = TraceContextTextMapPropagator()
OUTBOX_CONTEXT = "_trace_context"


def configure_tracing(service_name):
    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
    if os.getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT") or os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)


@contextmanager
def span(name, **options):
    with TRACER.start_as_current_span(
        name, record_exception=False, set_status_on_exception=False, **options,
    ) as current:
        try:
            yield current
        except Exception as error:
            current.set_attribute("error.type", type(error).__name__)
            current.set_status(StatusCode.ERROR)
            raise


def trace_headers():
    carrier = {}
    PROPAGATOR.inject(carrier)
    return carrier


def extract_context(carrier):
    # AMQP clients can represent header values as bytes. Ignore other types.
    headers = {}
    if isinstance(carrier, Mapping) or callable(getattr(carrier, "get", None)):
        for key in ("traceparent", "tracestate"):
            value = carrier.get(key)
            if isinstance(value, bytes):
                try:
                    value = value.decode("ascii")
                except UnicodeDecodeError:
                    continue
            if isinstance(value, str):
                headers[key] = value
    return PROPAGATOR.extract(headers)


def outbox_body(body):
    headers = trace_headers()
    return {**body, OUTBOX_CONTEXT: headers} if headers else body


class JsonLogFormatter(logging.Formatter):
    def format(self, record):
        current = trace.get_current_span().get_span_context()
        entry = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": (
                record.getMessage() if record.name == "logiandes5" or record.name.startswith("logiandes5.")
                else "Diagnóstico de dependencia"
            ),
            "trace_id": f"{current.trace_id:032x}" if current.is_valid else None,
            "span_id": f"{current.span_id:016x}" if current.is_valid else None,
        }
        if record.exc_info and record.exc_info[0]:
            entry["error_type"] = record.exc_info[0].__name__
        return json.dumps(entry, ensure_ascii=False)
