import asyncio
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI

from app.config import settings
from app.services.kafka_consumer import KafkaConsumerService
from app.services.ohlc_aggregator import OHLCAggregator
from app.services.db_writer import db_writer


kafka_consumer: KafkaConsumerService = None
ohlc_aggregator: OHLCAggregator = None
consumer_thread: threading.Thread = None
flush_task: asyncio.Task = None

metrics = {
    "ticks_processed": 0,
    "candles_written": 0,
    "errors": 0,
}


def on_tick_message(tick: dict) -> None:
    global metrics

    try:
        completed_candle = ohlc_aggregator.process_tick(tick)
        metrics["ticks_processed"] += 1

        if completed_candle:
            if db_writer.write_candle(completed_candle):
                metrics["candles_written"] += 1
                print(
                    f"Candle written: {completed_candle.product_id} @ {completed_candle.timestamp}"
                )
            else:
                metrics["errors"] += 1

    except Exception as e:
        metrics["errors"] += 1
        print(f"Tick processing error: {e}")


async def periodic_flush():
    while True:
        await asyncio.sleep(settings.OHLC_FLUSH_INTERVAL_SECONDS)

        completed = ohlc_aggregator.flush_completed()
        for candle in completed:
            if db_writer.write_candle(candle):
                metrics["candles_written"] += 1
                print(f"Flushed candle: {candle.product_id} @ {candle.timestamp}")


def run_consumer():
    kafka_consumer.consume()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global kafka_consumer, ohlc_aggregator, consumer_thread, flush_task

    print(f"Starting {settings.SERVICE_NAME}")

    ohlc_aggregator = OHLCAggregator()
    db_writer.connect()

    kafka_consumer = KafkaConsumerService(on_message=on_tick_message)
    kafka_consumer.connect()

    consumer_thread = threading.Thread(target=run_consumer, daemon=True)
    consumer_thread.start()

    flush_task = asyncio.create_task(periodic_flush())

    yield

    print("Shutting down...")

    if kafka_consumer:
        kafka_consumer.close()

    if flush_task:
        flush_task.cancel()

    if ohlc_aggregator:
        remaining = ohlc_aggregator.flush_completed(datetime.now(timezone.utc))
        for candle in remaining:
            db_writer.write_candle(candle)

    db_writer.close()


app = FastAPI(
    title="KokOps Processing Service",
    description="Kafka consumer → OHLC aggregation → PostgreSQL",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": settings.SERVICE_NAME,
        "kafka_connected": kafka_consumer.is_connected if kafka_consumer else False,
        "db_connected": db_writer.is_connected,
    }


@app.get("/ready")
async def ready():
    is_ready = (
        kafka_consumer is not None
        and kafka_consumer.is_connected
        and db_writer.is_connected
    )
    return {
        "status": "ready" if is_ready else "not_ready",
        "service": settings.SERVICE_NAME,
    }


@app.get("/metrics")
async def get_metrics():
    return {
        **metrics,
        "active_candles": ohlc_aggregator.active_candle_count if ohlc_aggregator else 0,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
    )
