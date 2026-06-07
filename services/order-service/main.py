from fastapi import FastAPI,Request
from pydantic import BaseModel
import httpx
import uuid
from middleware import logging_middleware
from prometheus_fastapi_instrumentator import Instrumentator
from common.tracing import setup_tracing
from common.kafka.client import TOPICS, create_producer, publish_event

app = FastAPI()

setup_tracing("order-service", app)

instrumentator = Instrumentator(
    should_group_status_codes=True,
    should_ignore_untemplated=True,
    should_respect_env_var=False,
)

instrumentator.instrument(app).expose(app,include_in_schema=True)

app.middleware("http")(logging_middleware)

from common.logger import configure_logging

logger = configure_logging()
kafka_producer = create_producer()


class OrderRequest(BaseModel):
    product_name: str
    amount: float


@app.post("/create-order")
async def create_order(data: OrderRequest,request:Request):
    x_request_id = request.state.request_id
    order_id = str(uuid.uuid4())

    logger.info(
        "order_created",
        order_id=order_id,
        request_id=x_request_id,
        amount=data.amount
    )

    partition, offset = publish_event(
        kafka_producer,
        TOPICS["orders_created"],
        {
            "order_id": order_id,
            "amount": data.amount,
            "request_id": x_request_id,
        },
        "order-service",
    )

    logger.info(
        "kafka_message_produced",
        topic=TOPICS["orders_created"],
        partition=partition,
        offset=offset,
        order_id=order_id,
        request_id=x_request_id,
    )

    async with httpx.AsyncClient() as client:

        payment_response = await client.post(
            "http://payment-service:8002/process-payment",
            json={
                "order_id": order_id,
                "amount": data.amount
            },
                headers={
                "X-Request-ID": x_request_id
            }
        )

        logger.info(
                "payment_response_received",
                order_id=order_id,
                request_id=x_request_id,
                payment_result=payment_response.json()
        )

    return {
        "order_id": order_id,
        "payment": payment_response.json()
    }
