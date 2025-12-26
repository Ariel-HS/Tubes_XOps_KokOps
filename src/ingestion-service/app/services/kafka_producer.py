import json
from typing import Optional, Callable
from confluent_kafka import Producer, KafkaError
from confluent_kafka.admin import AdminClient, NewTopic

from app.config import settings


class KafkaProducerService:

    def __init__(self):
        self._producer: Optional[Producer] = None
        self._is_connected: bool = False

    def connect(self) -> None:
        config = {
            "bootstrap.servers": settings.KAFKA_BOOTSTRAP_SERVERS,
            "client.id": settings.SERVICE_NAME,
            "delivery.timeout.ms": settings.KAFKA_DELIVERY_TIMEOUT_MS,
            "batch.num.messages": settings.KAFKA_BATCH_NUM_MESSAGES,
            "linger.ms": settings.KAFKA_LINGER_MS,
        }

        self._producer = Producer(config)
        self._is_connected = True
        print(f"Kafka producer connected to {settings.KAFKA_BOOTSTRAP_SERVERS}")

    def ensure_topic_exists(self) -> None:
        admin_config = {
            "bootstrap.servers": settings.KAFKA_BOOTSTRAP_SERVERS,
        }
        admin = AdminClient(admin_config)

        metadata = admin.list_topics(timeout=10)
        if settings.KAFKA_TOPIC not in metadata.topics:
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
        if not self._producer:
            raise RuntimeError("Producer not connected. Call connect() first.")

        value = json.dumps(message).encode("utf-8")

        key = message.get("product_id", "unknown").encode("utf-8")

        self._producer.produce(
            topic=settings.KAFKA_TOPIC,
            key=key,
            value=value,
            callback=on_delivery or self._default_callback,
        )

        self._producer.poll(0)

    def _default_callback(self, err: Optional[KafkaError], _msg) -> None:
        if err:
            print(f"Delivery failed: {err}")

    def flush(self, timeout: float = 10.0) -> int:
        if self._producer:
            return self._producer.flush(timeout)
        return 0

    def close(self) -> None:
        if self._producer:
            self.flush()
            self._producer = None
            self._is_connected = False
            print("Kafka producer closed")

    @property
    def is_connected(self) -> bool:
        return self._is_connected


kafka_producer = KafkaProducerService()
