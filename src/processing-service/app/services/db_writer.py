from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.services.ohlc_aggregator import OHLCCandle


class DatabaseWriter:
    """Writes OHLC candles and raw ticks to PostgreSQL."""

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

    def write_candle(self, candle: OHLCCandle) -> bool:
        """
        Write OHLC candle to database.

        Uses upsert to handle duplicate timestamps.
        """
        if not self._session_factory:
            raise RuntimeError("Database not connected. Call connect() first.")

        session = self._session_factory()
        try:
            query = text(
                """
                INSERT INTO ohlc_candles 
                    (product_id, timestamp, interval, open, high, low, close, volume)
                VALUES 
                    (:product_id, :timestamp, :interval, :open, :high, :low, :close, :volume)
                ON CONFLICT (product_id, timestamp, interval) 
                DO UPDATE SET
                    open = EXCLUDED.open,
                    high = EXCLUDED.high,
                    low = EXCLUDED.low,
                    close = EXCLUDED.close,
                    volume = EXCLUDED.volume
            """
            )

            session.execute(
                query,
                {
                    "product_id": candle.product_id,
                    "timestamp": candle.timestamp,
                    "interval": candle.interval,
                    "open": candle.open,
                    "high": candle.high,
                    "low": candle.low,
                    "close": candle.close,
                    "volume": candle.volume,
                },
            )
            session.commit()
            return True

        except SQLAlchemyError as e:
            session.rollback()
            print(f"Database write error: {e}")
            return False
        finally:
            session.close()

    def write_raw_tick(self, tick: dict) -> bool:
        """Write raw tick to database for debugging."""
        if not self._session_factory:
            return False

        session = self._session_factory()
        try:
            query = text(
                """
                INSERT INTO raw_ticks 
                    (product_id, price, volume_24h, best_bid, best_ask, side, timestamp, sequence)
                VALUES 
                    (:product_id, :price, :volume_24h, :best_bid, :best_ask, :side, :timestamp, :sequence)
            """
            )

            session.execute(
                query,
                {
                    "product_id": tick.get("product_id"),
                    "price": tick.get("price"),
                    "volume_24h": tick.get("volume_24h"),
                    "best_bid": tick.get("best_bid"),
                    "best_ask": tick.get("best_ask"),
                    "side": tick.get("side"),
                    "timestamp": tick.get("time"),
                    "sequence": tick.get("sequence"),
                },
            )
            session.commit()
            return True

        except SQLAlchemyError as e:
            session.rollback()
            print(f"Raw tick write error: {e}")
            return False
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
db_writer = DatabaseWriter()
