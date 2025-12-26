import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from typing import Optional
import logging

from app.config import settings

logger = logging.getLogger(__name__)


class DatabaseClient:
    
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


db_client = DatabaseClient()
