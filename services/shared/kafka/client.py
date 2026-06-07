import json
import os
from typing import Any

from confluent_kafka import Consumer, Producer
from opentelemetry import context
from opentelemetry.propagate import extract, inject
from prometheus_client import Counter

KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
KAFKA_CONSUMER_GROUP = os.getenv("KAFKA_CONSUMER_GROUP", "event-consumer-group")

TOPICS = {
    "orders_created": "orders.created",
    "payments_completed": "payments.completed",
    "payments_failed": "payments.failed",
}

ALL_TOPICS = list(TOPICS.values())

MESSAGES_PRODUCED = Counter(
    "kafka_messages_produced_total",
    "Total Kafka messages produced",
    ["topic", "service"],
)

MESSAGES_CONSUMED = Counter(
    "kafka_messages_consumed_total",
    "Total Kafka messages consumed",
    ["topic", "service"],
)


def create_producer() -> Producer:
    return Producer({"bootstrap.servers": KAFKA_BOOTSTRAP_SERVERS})


def create_consumer() -> Consumer:
    return Consumer(
        {
            "bootstrap.servers": KAFKA_BOOTSTRAP_SERVERS,
            "group.id": KAFKA_CONSUMER_GROUP,
            "auto.offset.reset": "earliest",
            "enable.auto.commit": True,
        }
    )


def _inject_trace_headers() -> list[tuple[str, bytes]]:
    carrier: dict[str, str] = {}
    inject(carrier)
    return [(key, value.encode("utf-8")) for key, value in carrier.items()]


def publish_event(
    producer: Producer,
    topic: str,
    payload: dict[str, Any],
    service_name: str,
) -> tuple[int, int]:
    headers = _inject_trace_headers()
    value = json.dumps(payload).encode("utf-8")

    delivery_result: dict[str, int] = {}

    def on_delivery(err, msg):
        if err is None and msg is not None:
            delivery_result["partition"] = msg.partition()
            delivery_result["offset"] = msg.offset()

    producer.produce(
        topic=topic,
        value=value,
        headers=headers,
        callback=on_delivery,
    )
    producer.poll(0)
    producer.flush()

    MESSAGES_PRODUCED.labels(topic=topic, service=service_name).inc()

    return delivery_result.get("partition", -1), delivery_result.get("offset", -1)


def extract_trace_context(headers: list[tuple[str, bytes]] | None):
    if not headers:
        return context.attach(context.Context())

    carrier = {
        key: value.decode("utf-8") if isinstance(value, bytes) else value
        for key, value in headers
    }
    return context.attach(extract(carrier))


def record_message_consumed(topic: str, service_name: str) -> None:
    MESSAGES_CONSUMED.labels(topic=topic, service=service_name).inc()
