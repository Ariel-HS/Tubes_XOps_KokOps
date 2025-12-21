import json
from typing import Optional, Callable
from confluent_kafka import Producer, KafkaError
from confluent_kafka.admin import AdminClient, NewTopic

from app.config import settings


class KafkaProducerService:
    """
    Kafka producer wrapper.

    Handles:
    - Producer initialization with configuration
    - Message serialization (JSON)
    - Delivery callbacks for error handling
    - Topic creation if not exists
    """

    def __init__(self):
        self._producer: Optional[Producer] = None
        self._is_connected: bool = False

    def connect(self) -> None:
        """
        Initialize Kafka producer.

        Configuration uses environment variables via settings.
        """
        config = {
            "bootstrap.servers": settings.KAFKA_BOOTSTRAP_SERVERS,
            "client.id": settings.SERVICE_NAME,
            # Delivery timeout from env (default: 30000ms)
            "delivery.timeout.ms": settings.KAFKA_DELIVERY_TIMEOUT_MS,
            # Batch settings for throughput from env
            "batch.num.messages": settings.KAFKA_BATCH_NUM_MESSAGES,
            "linger.ms": settings.KAFKA_LINGER_MS,
        }

        self._producer = Producer(config)
        self._is_connected = True
        print(f"Kafka producer connected to {settings.KAFKA_BOOTSTRAP_SERVERS}")

    def ensure_topic_exists(self) -> None:
        """
        Create topic if it doesn't exist.

        Called during startup to ensure Kafka is ready.
        """
        admin_config = {
            "bootstrap.servers": settings.KAFKA_BOOTSTRAP_SERVERS,
        }
        admin = AdminClient(admin_config)

        # Check if topic exists
        metadata = admin.list_topics(timeout=10)
        if settings.KAFKA_TOPIC not in metadata.topics:
            # Create topic with default settings
            topic = NewTopic(
                settings.KAFKA_TOPIC,
                num_partitions=3,
                replication_factor=1,
            )
            futures = admin.create_topics([topic])
            for topic_name, future in futures.items():
                try:
                    future.result()
                    print(f"Created topic: {topic_name}")
                except KafkaError as e:
                    print(f"Topic creation failed: {e}")

    def produce(
        self,
        message: dict,
        on_delivery: Optional[Callable] = None,
    ) -> None:
        """
        Produce message to Kafka topic.

        Args:
            message: Dictionary to serialize as JSON
            on_delivery: Optional callback for delivery confirmation
        """
        if not self._producer:
            raise RuntimeError("Producer not connected. Call connect() first.")

        # Serialize message to JSON
        value = json.dumps(message).encode("utf-8")

        # Use product_id as key for partitioning (same product → same partition)
        key = message.get("product_id", "unknown").encode("utf-8")

        self._producer.produce(
            topic=settings.KAFKA_TOPIC,
            key=key,
            value=value,
            callback=on_delivery or self._default_callback,
        )

        # Trigger delivery callbacks
        self._producer.poll(0)

    def _default_callback(self, err: Optional[KafkaError], _msg) -> None:
        """Default delivery callback."""
        if err:
            print(f"Delivery failed: {err}")

    def flush(self, timeout: float = 10.0) -> int:
        """
        Flush pending messages.

        Args:
            timeout: Maximum time to wait

        Returns:
            Number of messages still in queue
        """
        if self._producer:
            return self._producer.flush(timeout)
        return 0

    def close(self) -> None:
        """Close producer connection."""
        if self._producer:
            self.flush()
            self._producer = None
            self._is_connected = False
            print("Kafka producer closed")

    @property
    def is_connected(self) -> bool:
        """Check if producer is connected."""
        return self._is_connected


# Singleton instance
kafka_producer = KafkaProducerService()
