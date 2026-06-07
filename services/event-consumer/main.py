import signal
import threading

from prometheus_client import start_http_server

from common.logger import configure_logging
from common.tracing import setup_tracing
from consumer import run_consumer

SERVICE_NAME = "event-consumer"
METRICS_PORT = 8003

logger = configure_logging()
stop_event = threading.Event()
metrics_server = None


def shutdown(signum, _frame):
    logger.info("shutdown_signal_received", signal=signum)
    stop_event.set()


def main() -> None:
    global metrics_server

    setup_tracing(SERVICE_NAME)
    metrics_server = start_http_server(METRICS_PORT)
    logger.info("metrics_server_started", port=METRICS_PORT)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    try:
        run_consumer(stop_event)
    finally:
        if metrics_server is not None:
            metrics_server.shutdown()
            logger.info("metrics_server_stopped")


if __name__ == "__main__":
    main()
