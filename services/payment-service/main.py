from fastapi import FastAPI,Request
from pydantic import BaseModel
import random
import asyncio
from middleware import logging_middleware
from prometheus_fastapi_instrumentator import Instrumentator
from common.tracing import setup_tracing
from common.kafka.client import TOPICS, create_producer, publish_event

from common.logger import configure_logging

logger = configure_logging()
kafka_producer = create_producer()

app = FastAPI()

setup_tracing("payment-service", app)

instrumentator = Instrumentator(
    should_group_status_codes=True,
    should_ignore_untemplated=True,
    should_respect_env_var=False,
)

instrumentator.instrument(app).expose(app,include_in_schema=True)

app.middleware("http")(logging_middleware)


class PaymentRequest(BaseModel):
    order_id: str
    amount: float


def publish_payment_event(topic: str, data: PaymentRequest, request_id: str, status: str):
    partition, offset = publish_event(
        kafka_producer,
        topic,
        {
            "order_id": data.order_id,
            "amount": data.amount,
            "request_id": request_id,
            "status": status,
        },
        "payment-service",
    )

    logger.info(
        "kafka_message_produced",
        topic=topic,
        partition=partition,
        offset=offset,
        order_id=data.order_id,
        request_id=request_id,
        status=status,
    )


@app.post("/process-payment")
async def process_payment(data: PaymentRequest,request:Request):
    x_request_id = request.state.request_id

    logger.info(
        "payment_started",
           request_id=x_request_id,
        order_id=data.order_id,
        amount=data.amount
    )

    # simulate latency
    await asyncio.sleep(random.uniform(0.1, 1.0))

    # simulate failures
    if random.randint(1, 10) <= 2:

        logger.error(
            "payment_failed",
            request_id=x_request_id,
            order_id=data.order_id
        )

        publish_payment_event(
            TOPICS["payments_failed"],
            data,
            x_request_id,
            "failed",
        )

        return {
            "status": "failed",
            "order_id": data.order_id
        }
    

    logger.info(
        "payment_completed",
        request_id=x_request_id,
        order_id=data.order_id
    )

    publish_payment_event(
        TOPICS["payments_completed"],
        data,
        x_request_id,
        "success",
    )

    return {
        "status": "success",
        "order_id": data.order_id
    }
