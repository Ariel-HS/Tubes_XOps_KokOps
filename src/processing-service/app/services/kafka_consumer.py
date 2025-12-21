import json
from typing import Callable, Optional
from confluent_kafka import Consumer, KafkaError, KafkaException

from app.config import settings


class KafkaConsumerService:
    """Kafka consumer for processing tick data."""

    def __init__(self, on_message: Callable[[dict], None]):
        self._on_message = on_message
        self._consumer: Optional[Consumer] = None
        self._is_running = False

    def connect(self) -> None:
        """Initialize Kafka consumer."""
        config = {
            "bootstrap.servers": settings.KAFKA_BOOTSTRAP_SERVERS,
            "group.id": settings.KAFKA_CONSUMER_GROUP,
            "auto.offset.reset": settings.KAFKA_AUTO_OFFSET_RESET,
            "enable.auto.commit": settings.KAFKA_ENABLE_AUTO_COMMIT,
            "auto.commit.interval.ms": settings.KAFKA_AUTO_COMMIT_INTERVAL_MS,
        }

        self._consumer = Consumer(config)
        self._consumer.subscribe([settings.KAFKA_TOPIC])
        print(f"Kafka consumer connected to {settings.KAFKA_BOOTSTRAP_SERVERS}")
        print(f"Subscribed to topic: {settings.KAFKA_TOPIC}")

    def consume(self, timeout: float = 1.0) -> None:
        """
        Consume messages in a loop.

        Call this in a separate thread or async task.
        """
        if not self._consumer:
            raise RuntimeError("Consumer not connected. Call connect() first.")

        self._is_running = True

        while self._is_running:
            try:
                msg = self._consumer.poll(timeout)

                if msg is None:
                    continue

                if msg.error():
                    if msg.error().code() == KafkaError._PARTITION_EOF:
                        continue
                    raise KafkaException(msg.error())

                # Deserialize JSON message
                value = json.loads(msg.value().decode("utf-8"))
                self._on_message(value)

            except json.JSONDecodeError as e:
                print(f"JSON decode error: {e}")
            except KafkaException as e:
                print(f"Kafka error: {e}")

    def stop(self) -> None:
        """Stop consuming messages."""
        self._is_running = False

    def close(self) -> None:
        """Close consumer connection."""
        self.stop()
        if self._consumer:
            self._consumer.close()
            self._consumer = None
            print("Kafka consumer closed")

    @property
    def is_connected(self) -> bool:
        return self._consumer is not None
