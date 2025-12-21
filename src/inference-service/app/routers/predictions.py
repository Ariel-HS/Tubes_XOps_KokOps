"""Predictions Router"""

from datetime import datetime, timezone
from enum import Enum

from fastapi import APIRouter
from pydantic import BaseModel


class Signal(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


class PredictionResponse(BaseModel):
    signal: Signal
    confidence: float
    timestamp: str
    price: float
    sma_short: float
    sma_long: float


class SignalHistoryItem(BaseModel):
    signal: Signal
    timestamp: str
    price: float


router = APIRouter()


@router.get("/predict", response_model=PredictionResponse)
async def get_prediction() -> PredictionResponse:
    return PredictionResponse(
        signal=Signal.HOLD,
        confidence=0.0,
        timestamp=datetime.now(timezone.utc).isoformat(),
        price=0.0,
        sma_short=0.0,
        sma_long=0.0,
    )


@router.get("/signals", response_model=list[SignalHistoryItem])
async def get_signal_history(limit: int = 50) -> list[SignalHistoryItem]:
    return []
