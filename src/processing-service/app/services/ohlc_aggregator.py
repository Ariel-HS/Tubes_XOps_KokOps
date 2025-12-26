from datetime import datetime, timezone
from typing import Dict, Optional
from dataclasses import dataclass, field
from dateutil import parser as date_parser

from app.config import settings


@dataclass
class OHLCCandle:

    product_id: str
    timestamp: datetime
    interval: str
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    tick_count: int = 0

    def update(self, price: float, volume: float = 0.0) -> None:
        if self.tick_count == 0:
            self.open = price
        self.high = max(self.high, price)
        self.low = min(self.low, price)
        self.close = price
        self.volume += volume
        self.tick_count += 1


class OHLCAggregator:

    def __init__(self):
        self._candles: Dict[tuple, OHLCCandle] = {}
        self._interval_seconds = settings.OHLC_INTERVAL_SECONDS

    def process_tick(self, tick: dict) -> Optional[OHLCCandle]:
        product_id = tick.get("product_id")
        price = tick.get("price")
        tick_time_str = tick.get("time")

        if not all([product_id, price, tick_time_str]):
            return None

        tick_time = date_parser.isoparse(tick_time_str)

        interval_start = self._get_interval_start(tick_time)

        key = (product_id, interval_start)

        completed_candle = None
        for existing_key in list(self._candles.keys()):
            if existing_key[0] == product_id and existing_key[1] < interval_start:
                completed_candle = self._candles.pop(existing_key)

        if key not in self._candles:
            self._candles[key] = OHLCCandle(
                product_id=product_id,
                timestamp=interval_start,
                interval=f"{self._interval_seconds}s",
                open=price,
                high=price,
                low=price,
                close=price,
            )

        self._candles[key].update(price)

        return completed_candle

    def _get_interval_start(self, dt: datetime) -> datetime:
        timestamp = dt.timestamp()
        interval_start_ts = (
            timestamp // self._interval_seconds
        ) * self._interval_seconds
        return datetime.fromtimestamp(interval_start_ts, tz=timezone.utc)

    def flush_completed(self, current_time: Optional[datetime] = None) -> list:
        """
        Flush all completed candles (intervals that have ended).

        Args:
            current_time: Current time (defaults to now)

        Returns:
            List of completed OHLCCandle objects
        """
        if current_time is None:
            current_time = datetime.now(timezone.utc)

        current_interval = self._get_interval_start(current_time)
        completed = []

        for key in list(self._candles.keys()):
            if key[1] < current_interval:
                completed.append(self._candles.pop(key))

        return completed

    @property
    def active_candle_count(self) -> int:
        return len(self._candles)
