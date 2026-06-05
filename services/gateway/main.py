from fastapi import FastAPI,Request
from pydantic import BaseModel
import httpx
import uuid
from middleware import logging_middleware

from common.logger import configure_logging

logger = configure_logging()

app = FastAPI()

app.middleware("http")(logging_middleware)

class CreateOrderRequest(BaseModel):
    product_name: str
    amount: float


@app.post("/orders")
async def create_order(data: CreateOrderRequest,request:Request):
    
    request_id = request.state.request_id

    logger.info(
        "incoming_order_request",
        request_id=request_id,
        product_name=data.product_name,
        amount=data.amount
    )

    async with httpx.AsyncClient() as client:

        response = await client.post(
            "http://order-service:8001/create-order",
            json=data.model_dump(),
            headers={
                "X-Request-ID": request_id
            }
        )

        logger.info(
            "order_request_completed",
             request_id=request_id,
        )

    return response.json()