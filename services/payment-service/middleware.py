import time
import uuid

from fastapi import Request

from common.logger import configure_logging

logger = configure_logging()



async def logging_middleware(request: Request, call_next):

    start_time = time.time()

    request_id = request.headers.get("X-Request-ID")

    if not request_id:
        request_id = f"req-{uuid.uuid4()}"

    request.state.request_id = request_id

    response = await call_next(request)

    latency_ms = round(
        (time.time() - start_time) * 1000,
        2
    )

    response.headers["X-Request-ID"] = request_id

    logger.info(
        "request_completed",
        request_id=request_id,
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        latency_ms=latency_ms
    )

    

    return response