from dataclasses import dataclass
from typing import Optional
from enum import Enum

import pandas as pd
import numpy as np

from app.config import settings


class Signal(str, Enum):

    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


@dataclass
class Prediction:

    product_id: str
    signal: Signal
    confidence: float
    price: float
    sma_short: float
    sma_long: float
    model_version: str
    candle_count: int


class SMAPredictor:

    def __init__(self):
        self.short_window = settings.SMA_SHORT_WINDOW
        self.long_window = settings.SMA_LONG_WINDOW
        self.model_version = settings.MODEL_VERSION
        self.min_candles = settings.MIN_CANDLES_REQUIRED

    def predict(self, df: pd.DataFrame, product_id: str) -> Optional[Prediction]:
        if len(df) < self.min_candles:
            return None

        df = df.copy()
        df["sma_short"] = df["close"].rolling(window=self.short_window).mean()
        df["sma_long"] = df["close"].rolling(window=self.long_window).mean()

        latest = df.iloc[-1]
        previous = df.iloc[-2] if len(df) > 1 else None

        sma_short = latest["sma_short"]
        sma_long = latest["sma_long"]
        current_price = latest["close"]

        if pd.isna(sma_short) or pd.isna(sma_long):
            return None

        signal = self._calculate_signal(
            sma_short,
            sma_long,
            previous["sma_short"] if previous is not None else sma_short,
            previous["sma_long"] if previous is not None else sma_long,
        )

        confidence = self._calculate_confidence(sma_short, sma_long, current_price)

        return Prediction(
            product_id=product_id,
            signal=signal,
            confidence=confidence,
            price=current_price,
            sma_short=sma_short,
            sma_long=sma_long,
            model_version=self.model_version,
            candle_count=len(df),
        )

    def _calculate_signal(
        self,
        sma_short: float,
        sma_long: float,
        prev_sma_short: float,
        prev_sma_long: float,
    ) -> Signal:
        current_above = sma_short > sma_long
        previous_above = prev_sma_short > prev_sma_long

        if current_above and not previous_above:
            return Signal.BUY
        elif not current_above and previous_above:
            return Signal.SELL
        else:
            return Signal.HOLD

    def _calculate_confidence(
        self,
        sma_short: float,
        sma_long: float,
        price: float,
    ) -> float:
        """
        Calculate confidence based on SMA divergence.

        Higher divergence = higher confidence in the signal.
        """
        if sma_long == 0:
            return 0.5

        # Divergence percentage
        divergence = abs(sma_short - sma_long) / sma_long

        # Map to confidence (0.5 to 0.95)
        confidence = min(0.5 + (divergence * 10), 0.95)

        return round(confidence, 4)


# Singleton instance
predictor = SMAPredictor()
