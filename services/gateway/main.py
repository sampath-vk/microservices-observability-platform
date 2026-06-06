from fastapi import FastAPI,Request
from pydantic import BaseModel
import httpx
import uuid
from middleware import logging_middleware
from prometheus_fastapi_instrumentator import Instrumentator
from common.tracing import setup_tracing
from opentelemetry import trace

from common.logger import configure_logging

logger = configure_logging()

app = FastAPI()

setup_tracing("gateway", app)

tracer = trace.get_tracer(__name__)

instrumentator = Instrumentator(
    should_group_status_codes=True,
    should_ignore_untemplated=True,
    should_respect_env_var=False,
)

instrumentator.instrument(app)
instrumentator.expose(app, include_in_schema=True)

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
    with tracer.start_as_current_span("create_order_call") as span:
        span.set_attribute("product_name",data.product_name)
        span.set_attribute("amount",data.amount)
        async with httpx.AsyncClient() as client:

            response = await client.post(
                "http://order-service:8001/create-order",
                json=data.model_dump(),
                headers={
                    "X-Request-ID": request_id
                }
            )

            span.set_attribute(
                "http.response.status_code",
                response.status_code
            )

    logger.info(
        "order_request_completed",
        request_id=request_id,
    )

    return response.json()