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

    # Server configuration
    HOST: str = "0.0.0.0"
    PORT: int = 8001
    SERVICE_NAME: str = "inference-service"
    DEBUG: bool = False

    # Database configuration
    DATABASE_URL: str

    # SMA strategy parameters
    SMA_SHORT_WINDOW: int = 5
    SMA_LONG_WINDOW: int = 20

    # MLflow configuration (optional for now)
    MLFLOW_TRACKING_URI: Optional[str] = None
    MODEL_NAME: str = "sma-crossover"
    MODEL_VERSION: str = "1.0.0"

    # Prediction configuration
    MIN_CANDLES_REQUIRED: int = 20
    DEFAULT_PRODUCT_ID: str = "BTC-USD"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def validate_database_url(cls, v: Optional[str]) -> str:
        if not v:
            raise ValueError("DATABASE_URL is required")
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
