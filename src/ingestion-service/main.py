import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from app.config import settings
from app.services.kafka_producer import kafka_producer
from app.services.coinbase_client import CoinbaseWebSocketClient


def on_ticker_message(message: dict) -> None:
    """
    Callback for ticker messages from Coinbase.

    Produces message to Kafka topic.
    """
    try:
        kafka_producer.produce(message)
    except Exception as e:
        print(f"Failed to produce message: {e}")


async def start_websocket_streaming(application: FastAPI):
    """Start WebSocket streaming in background."""
    application.state.websocket_client = CoinbaseWebSocketClient(
        on_message=on_ticker_message
    )
    await application.state.websocket_client.connect()


@asynccontextmanager
async def lifespan(application: FastAPI):
    """
    Application lifespan manager.

    Startup:
    - Connect Kafka producer
    - Ensure topic exists
    - Start WebSocket streaming

    Shutdown:
    - Close WebSocket
    - Flush and close Kafka producer
    """
    # Startup
    print(f"Starting {settings.SERVICE_NAME}")

    # Initialize Kafka
    kafka_producer.connect()
    kafka_producer.ensure_topic_exists()

    # Initialize state
    application.state.websocket_client = None

    # Start WebSocket in background task
    ws_task = asyncio.create_task(start_websocket_streaming(application))

    yield

    # Shutdown
    print("Shutting down")

    if application.state.websocket_client:
        await application.state.websocket_client.close()

    ws_task.cancel()
    kafka_producer.close()


app = FastAPI(
    title="KokOps Ingestion Service",
    description="Coinbase WebSocket to Kafka producer",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health(request: Request):
    """Health check endpoint."""
    ws_client = request.app.state.websocket_client
    return {
        "status": "healthy",
        "service": settings.SERVICE_NAME,
        "kafka_connected": kafka_producer.is_connected,
        "websocket_connected": (ws_client.is_connected if ws_client else False),
    }


@app.get("/ready")
async def ready(request: Request):
    """Readiness check - returns 200 only if all connections are up."""
    ws_client = request.app.state.websocket_client
    is_ready = (
        kafka_producer.is_connected and ws_client is not None and ws_client.is_connected
    )
    status = "ready" if is_ready else "not_ready"
    return {
        "status": status,
        "service": settings.SERVICE_NAME,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
    )
