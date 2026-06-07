import json
import threading

from confluent_kafka import KafkaException
from opentelemetry import context, trace

from common.kafka.client import (
    ALL_TOPICS,
    KAFKA_CONSUMER_GROUP,
    create_consumer,
    extract_trace_context,
    record_message_consumed,
)
from common.logger import configure_logging

logger = configure_logging()
tracer = trace.get_tracer(__name__)
SERVICE_NAME = "event-consumer"


def run_consumer(stop_event: threading.Event) -> None:
    consumer = create_consumer()
    consumer.subscribe(ALL_TOPICS)

    logger.info(
        "kafka_consumer_started",
        consumer_group=KAFKA_CONSUMER_GROUP,
        topics=ALL_TOPICS,
    )

    try:
        while not stop_event.is_set():
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                logger.error(
                    "kafka_consumer_error",
                    error=str(msg.error()),
                )
                continue

            token = extract_trace_context(msg.headers())
            try:
                with tracer.start_as_current_span("kafka_consume") as span:
                    span.set_attribute("messaging.system", "kafka")
                    span.set_attribute("messaging.destination.name", msg.topic())
                    span.set_attribute("messaging.kafka.partition", msg.partition())
                    span.set_attribute("messaging.kafka.offset", msg.offset())

                    payload = json.loads(msg.value().decode("utf-8"))
                    record_message_consumed(msg.topic(), SERVICE_NAME)

                    logger.info(
                        "kafka_message_consumed",
                        topic=msg.topic(),
                        partition=msg.partition(),
                        offset=msg.offset(),
                        consumer_group=KAFKA_CONSUMER_GROUP,
                        order_id=payload.get("order_id"),
                        request_id=payload.get("request_id"),
                        event_type=msg.topic(),
                    )
            finally:
                context.detach(token)
    except KafkaException as exc:
        logger.error("kafka_consumer_failed", error=str(exc))
    finally:
        consumer.close()
        logger.info("kafka_consumer_stopped")
