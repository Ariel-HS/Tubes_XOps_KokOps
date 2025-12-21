from datetime import datetime, timezone
from typing import Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.config import settings
from app.services.db_reader import db_reader
from app.services.sma_predictor import predictor, Signal


class PredictionResponse(BaseModel):
    """Prediction API response."""

    product_id: str
    signal: str
    confidence: float
    price: float
    sma_short: float
    sma_long: float
    model_version: str
    candle_count: int
    timestamp: str


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    service: str
    db_connected: bool


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    print(f"Starting {settings.SERVICE_NAME}")

    # Initialize database connection
    db_reader.connect()

    yield

    # Shutdown
    print("Shutting down...")
    db_reader.close()


app = FastAPI(
    title="KokOps Inference Service",
    description="ML model serving for crypto predictions",
    version="0.1.0",
    lifespan=lifespan,
)

# Enable CORS for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse)
async def health():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        service=settings.SERVICE_NAME,
        db_connected=db_reader.is_connected,
    )


@app.get("/ready")
async def ready():
    """Readiness check."""
    is_ready = db_reader.is_connected
    return {
        "status": "ready" if is_ready else "not_ready",
        "service": settings.SERVICE_NAME,
    }


@app.get("/predict", response_model=PredictionResponse)
async def predict(product_id: Optional[str] = None):
    """
    Get current prediction signal.

    Args:
        product_id: Trading pair (default: BTC-USD)

    Returns:
        Prediction with signal, confidence, and SMA values
    """
    product_id = product_id or settings.DEFAULT_PRODUCT_ID

    # Fetch OHLC data
    df = db_reader.get_candles_as_dataframe(
        product_id=product_id,
        limit=settings.MIN_CANDLES_REQUIRED * 2,
    )

    if df.empty:
        raise HTTPException(
            status_code=503,
            detail=f"No OHLC data available for {product_id}",
        )

    # Generate prediction
    prediction = predictor.predict(df, product_id)

    if prediction is None:
        raise HTTPException(
            status_code=503,
            detail=f"Insufficient data for prediction. Need at least {settings.MIN_CANDLES_REQUIRED} candles.",
        )

    return PredictionResponse(
        product_id=prediction.product_id,
        signal=prediction.signal.value,
        confidence=prediction.confidence,
        price=prediction.price,
        sma_short=prediction.sma_short,
        sma_long=prediction.sma_long,
        model_version=prediction.model_version,
        candle_count=prediction.candle_count,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@app.get("/config")
async def get_config():
    """Get current model configuration."""
    return {
        "sma_short_window": settings.SMA_SHORT_WINDOW,
        "sma_long_window": settings.SMA_LONG_WINDOW,
        "min_candles_required": settings.MIN_CANDLES_REQUIRED,
        "model_version": settings.MODEL_VERSION,
        "default_product_id": settings.DEFAULT_PRODUCT_ID,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
    )
