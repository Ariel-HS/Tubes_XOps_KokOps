"""
Database client for fetching OHLC data from PostgreSQL
"""
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from typing import Optional
import logging

from app.config import settings

logger = logging.getLogger(__name__)


class DatabaseClient:
    """Client for interacting with PostgreSQL database"""
    
    def __init__(self, database_url: Optional[str] = None):
        self.database_url = database_url or settings.DATABASE_URL
        logger.info(f"Connecting to database: {self.database_url}")
        self.engine = create_engine(self.database_url)
        self.SessionLocal = sessionmaker(bind=self.engine)
    
    def get_ohlc_data(
        self, 
        product_id: str = None, 
        limit: int = 100,
        interval: str = "60s"
    ) -> pd.DataFrame:
        """
        Fetch OHLC candle data from database
        
        Args:
            product_id: Trading pair (e.g., 'BTC-USD')
            limit: Number of candles to fetch
            interval: Candle interval
            
        Returns:
            DataFrame with OHLC data
        """
        product_id = product_id or settings.DEFAULT_PRODUCT_ID
        
        query = text("""
            SELECT 
                timestamp,
                open,
                high,
                low,
                close,
                volume
            FROM ohlc_candles
            WHERE product_id = :product_id
            AND interval = :interval
            ORDER BY timestamp DESC
            LIMIT :limit
        """)
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(
                    query, 
                    conn, 
                    params={
                        "product_id": product_id,
                        "interval": interval,
                        "limit": limit
                    }
                )
            
            if not df.empty:
                # Sort by timestamp ascending for calculations
                df = df.sort_values('timestamp').reset_index(drop=True)
                
            logger.info(f"Fetched {len(df)} OHLC candles for {product_id}")
            return df
            
        except Exception as e:
            logger.error(f"Error fetching OHLC data: {e}")
            return pd.DataFrame()
    
    def get_all_historical_data(
        self, 
        product_id: str = None
    ) -> pd.DataFrame:
        """
        Fetch all historical OHLC data for training
        
        Args:
            product_id: Trading pair
            
        Returns:
            DataFrame with all historical OHLC data
        """
        product_id = product_id or settings.DEFAULT_PRODUCT_ID
        
        query = text("""
            SELECT 
                timestamp,
                open,
                high,
                low,
                close,
                volume
            FROM ohlc_candles
            WHERE product_id = :product_id
            ORDER BY timestamp ASC
        """)
        
        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(query, conn, params={"product_id": product_id})
            
            logger.info(f"Fetched {len(df)} historical candles for training from {product_id}")
            return df
            
        except Exception as e:
            logger.error(f"Error fetching historical data: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return pd.DataFrame()
    
    def health_check(self) -> bool:
        """Check database connectivity"""
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return False

    def save_prediction(
        self,
        product_id: str,
        timestamp: str,
        signal: str,
        confidence: float,
        price: float,
        sma_short: float = None,
        sma_long: float = None,
        model_version: str = None
    ) -> bool:
        """
        Save prediction to database
        
        Args:
            product_id: Trading pair (e.g., 'BTC-USD')
            timestamp: Prediction timestamp
            signal: BUY, SELL, or HOLD
            confidence: Model confidence score
            price: Current price
            sma_short: Short SMA value
            sma_long: Long SMA value
            model_version: Model version string
            
        Returns:
            True if saved successfully
        """
        query = text("""
            INSERT INTO predictions (product_id, timestamp, signal, confidence, price, sma_short, sma_long, model_version)
            VALUES (:product_id, :timestamp, :signal, :confidence, :price, :sma_short, :sma_long, :model_version)
            ON CONFLICT (product_id, timestamp) DO UPDATE SET
                signal = EXCLUDED.signal,
                confidence = EXCLUDED.confidence,
                price = EXCLUDED.price,
                sma_short = EXCLUDED.sma_short,
                sma_long = EXCLUDED.sma_long,
                model_version = EXCLUDED.model_version
        """)
        
        try:
            with self.engine.connect() as conn:
                conn.execute(query, {
                    "product_id": product_id,
                    "timestamp": timestamp,
                    "signal": signal.upper(),
                    "confidence": confidence,
                    "price": price,
                    "sma_short": sma_short,
                    "sma_long": sma_long,
                    "model_version": model_version
                })
                conn.commit()
            logger.info(f"Saved prediction: {product_id} {signal} @ {timestamp}")
            return True
        except Exception as e:
            logger.error(f"Error saving prediction: {e}")
            return False


# Singleton instance
db_client = DatabaseClient()
