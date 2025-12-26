from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    
    HOST: str = "0.0.0.0"
    PORT: int = 8004
    SERVICE_NAME: str = "ml-engine"
    DEBUG: bool = False
    
    DATABASE_URL: str = "postgresql://kokops:kokops_dev@localhost:5434/kokops"
    
    MLFLOW_TRACKING_URI: str = "http://mlflow:5000"
    MLFLOW_EXPERIMENT_NAME: str = "cryzen-crypto-prediction"
    MODEL_NAME: str = "cryzen-signal-model"
    
    SMA_SHORT_WINDOW: int = 5
    SMA_LONG_WINDOW: int = 20
    MIN_CANDLES_REQUIRED: int = 20
    DEFAULT_PRODUCT_ID: str = "BTC-USD"
    
    TRAIN_TEST_SPLIT: float = 0.2
    RANDOM_STATE: int = 42
    
    class Config:
        env_file = ".env"
        case_sensitive = True
        protected_namespaces = ()


settings = Settings()
