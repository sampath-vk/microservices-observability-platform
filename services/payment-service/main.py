from fastapi import FastAPI,Request
from pydantic import BaseModel
import random
import asyncio
from middleware import logging_middleware

from common.logger import configure_logging

logger = configure_logging()

app = FastAPI()

app.middleware("http")(logging_middleware)


class PaymentRequest(BaseModel):
    order_id: str
    amount: float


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

        return {
            "status": "failed",
            "order_id": data.order_id
        }
    

    logger.info(
        "payment_completed",
        request_id=x_request_id,
        order_id=data.order_id
    )

    return {
        "status": "success",
        "order_id": data.order_id
    }