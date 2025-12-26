from functools import lru_cache
from typing import Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    HOST: str = "0.0.0.0"
    PORT: int = 8002

    KAFKA_BOOTSTRAP_SERVERS: str
    KAFKA_TOPIC: str

    KAFKA_DELIVERY_TIMEOUT_MS: int = 30000
    KAFKA_BATCH_NUM_MESSAGES: int = 100
    KAFKA_LINGER_MS: int = 10

    COINBASE_WS_URL: str
    COINBASE_PRODUCT_IDS: str  # Comma-separated list

    WS_RECONNECT_DELAY: int = 1
    WS_MAX_RECONNECT_DELAY: int = 60
    WS_PING_INTERVAL: int = 30

    # WebSocket ping timeout (seconds)
    WS_PING_TIMEOUT: int = 10

    # SSL verification (set to False for development if behind corporate proxy)
    SSL_VERIFY: bool = True

    # Service identification
    SERVICE_NAME: str = "ingestion-service"

    @property
    def product_ids_list(self) -> list[str]:
        """Parse comma-separated product IDs into list."""
        return [p.strip() for p in self.COINBASE_PRODUCT_IDS.split(",")]

    @field_validator("KAFKA_BOOTSTRAP_SERVERS", mode="before")
    @classmethod
    def validate_kafka_servers(cls, v: Optional[str]) -> str:
        if not v:
            raise ValueError("KAFKA_BOOTSTRAP_SERVERS is required")
        return v


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()
