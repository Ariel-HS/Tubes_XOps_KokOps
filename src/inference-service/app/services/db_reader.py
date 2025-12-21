from typing import List, Optional
from datetime import datetime, timedelta, timezone
from dataclasses import dataclass

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings


@dataclass
class OHLCCandle:
    """OHLC candle data."""

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


class DatabaseReader:
    """Read-only database connection for fetching OHLC data."""

    def __init__(self):
        self._engine = None
        self._session_factory = None

    def connect(self) -> None:
        """Initialize database connection."""
        self._engine = create_engine(
            settings.DATABASE_URL,
            pool_size=5,
            max_overflow=10,
            pool_pre_ping=True,
        )
        self._session_factory = sessionmaker(bind=self._engine)
        print(f"Database connected: {settings.DATABASE_URL.split('@')[1]}")

    def get_recent_candles(
        self,
        product_id: str,
        limit: int = 100,
    ) -> List[OHLCCandle]:
        """
        Fetch recent OHLC candles for a product.

        Args:
            product_id: Trading pair (e.g., BTC-USD)
            limit: Maximum number of candles to fetch

        Returns:
            List of OHLCCandle objects, ordered by timestamp ASC
        """
        if not self._session_factory:
            raise RuntimeError("Database not connected. Call connect() first.")

        session = self._session_factory()
        try:
            query = text(
                """
                SELECT timestamp, open, high, low, close, volume
                FROM ohlc_candles
                WHERE product_id = :product_id
                ORDER BY timestamp DESC
                LIMIT :limit
            """
            )

            result = session.execute(
                query,
                {
                    "product_id": product_id,
                    "limit": limit,
                },
            )

            candles = []
            for row in result:
                candles.append(
                    OHLCCandle(
                        timestamp=row.timestamp,
                        open=float(row.open),
                        high=float(row.high),
                        low=float(row.low),
                        close=float(row.close),
                        volume=float(row.volume),
                    )
                )

            # Return in ascending order (oldest first)
            return list(reversed(candles))

        except SQLAlchemyError as e:
            print(f"Database read error: {e}")
            return []
        finally:
            session.close()

    def get_candles_as_dataframe(
        self,
        product_id: str,
        limit: int = 100,
    ) -> pd.DataFrame:
        """
        Fetch recent candles as pandas DataFrame.

        Columns: timestamp, open, high, low, close, volume
        """
        candles = self.get_recent_candles(product_id, limit)

        if not candles:
            return pd.DataFrame(
                columns=["timestamp", "open", "high", "low", "close", "volume"]
            )

        return pd.DataFrame(
            [
                {
                    "timestamp": c.timestamp,
                    "open": c.open,
                    "high": c.high,
                    "low": c.low,
                    "close": c.close,
                    "volume": c.volume,
                }
                for c in candles
            ]
        )

    def get_latest_price(self, product_id: str) -> Optional[float]:
        """Get the latest closing price."""
        if not self._session_factory:
            return None

        session = self._session_factory()
        try:
            query = text(
                """
                SELECT close FROM ohlc_candles
                WHERE product_id = :product_id
                ORDER BY timestamp DESC
                LIMIT 1
            """
            )

            result = session.execute(query, {"product_id": product_id}).fetchone()
            return float(result.close) if result else None

        except SQLAlchemyError as e:
            print(f"Get latest price error: {e}")
            return None
        finally:
            session.close()

    def close(self) -> None:
        """Close database connection."""
        if self._engine:
            self._engine.dispose()
            self._engine = None
            self._session_factory = None
            print("Database connection closed")

    @property
    def is_connected(self) -> bool:
        return self._engine is not None


# Singleton instance
db_reader = DatabaseReader()
