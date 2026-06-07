from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.confluent_kafka import ConfluentKafkaInstrumentor


def setup_tracing(service_name: str, app=None):
    print(f"Tracing initialized for {service_name}")

    resource = Resource.create({
        "service.name": service_name
    })

    provider = TracerProvider(resource=resource)
    trace.set_tracer_provider(provider)

    otlp_exporter = OTLPSpanExporter(
        endpoint="http://otel-collector:4317",
        insecure=True
    )

    provider.add_span_processor(
        BatchSpanProcessor(otlp_exporter)
    )

    ConfluentKafkaInstrumentor().instrument()

    if app:
        FastAPIInstrumentor.instrument_app(app)

    HTTPXClientInstrumentor().instrument()


def add_trace_context(_, __, event_dict):
    span = trace.get_current_span()
    span_context = span.get_span_context()

    if span_context.is_valid:
        event_dict["trace_id"] = format(
            span_context.trace_id,
            "032x"
        )
        event_dict["span_id"] = format(
            span_context.span_id,
            "016x"
        )

    return event_dict
