"""
ML Engine Service - FastAPI application for crypto signal prediction
Cryzen Dashboard - IF4054 ITB
"""
from fastapi import FastAPI, HTTPException, BackgroundTasks, Body
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Dict, Any
from contextlib import asynccontextmanager
from datetime import datetime
import logging

from app.config import settings
from app.db_client import db_client
from app.model_manager import model_manager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ============================================================
# PYDANTIC MODELS
# ============================================================

class PredictRequest(BaseModel):
    """Request model for prediction"""
    product_id: Optional[str] = None
    method: Optional[str] = "auto"  # 'sma', 'ml', or 'auto'
    candles: Optional[int] = 100


class PredictResponse(BaseModel):
    """Response model for prediction - Compatible with frontend"""
    model_config = {"protected_namespaces": ()}
    
    product_id: str = "BTC-USD"
    signal: str
    confidence: float
    price: float = 0.0
    sma_short: float = 0.0
    sma_long: float = 0.0
    model_version: str = "ml-engine-v1.0"
    candle_count: int = 0
    timestamp: str = ""
    # Extended fields for ML
    method: Optional[str] = None
    probabilities: Optional[Dict[str, float]] = None
    message: Optional[str] = None


class RetrainRequest(BaseModel):
    """Request model for retraining"""
    product_id: Optional[str] = None
    log_to_mlflow: Optional[bool] = True


class RetrainResponse(BaseModel):
    """Response model for retraining"""
    status: str
    accuracy: Optional[float] = None
    train_samples: Optional[int] = None
    test_samples: Optional[int] = None
    message: Optional[str] = None
    features: Optional[list] = None


class HealthResponse(BaseModel):
    """Response model for health check - Compatible with frontend"""
    model_config = {"protected_namespaces": ()}
    
    status: str
    service: str
    db_connected: bool = True
    # Extended fields
    database: Optional[str] = None
    model_loaded: Optional[bool] = None
    mlflow_connected: Optional[bool] = None
    timestamp: Optional[str] = None


# ============================================================
# APP LIFECYCLE
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown events"""
    logger.info(f"Starting {settings.SERVICE_NAME}...")
    
    # Try to load existing model
    loaded = model_manager.load_model_local()
    
    # Verify model has all 3 classes (SELL, HOLD, BUY)
    if loaded and model_manager.model is not None:
        try:
            num_classes = len(model_manager.model.classes_)
            if num_classes < 3:
                logger.warning(f"Model only has {num_classes} classes, retraining from CSV...")
                loaded = False
        except Exception:
            pass
    
    if not loaded:
        logger.info("No valid local model found. Training from CSV...")
        # Train from CSV to ensure full 3-class model
        try:
            from scripts.warmup_training import run_warmup_training
            result = run_warmup_training()
            if result.get("status") == "success":
                logger.info(f"Warmup training completed! Accuracy: {result.get('accuracy', 'N/A'):.4f}")
                # Reload the newly trained model
                model_manager.load_model_local()
            else:
                logger.warning(f"Warmup training failed: {result.get('message', 'Unknown error')}")
                # Try MLflow as fallback
                model_manager.load_model_from_mlflow()
        except Exception as e:
            logger.warning(f"Auto-warmup error: {e}. Use /retrain or /warmup manually.")
            # Try MLflow as last resort
            model_manager.load_model_from_mlflow()
    
    if model_manager.model is not None:
        logger.info(f"Model loaded with {len(model_manager.model.classes_)} classes")
    else:
        logger.warning("No model available. Use /warmup endpoint to train.")
    
    yield
    
    logger.info(f"Shutting down {settings.SERVICE_NAME}...")


# ============================================================
# FASTAPI APP
# ============================================================

app = FastAPI(
    title="Cryzen ML Engine",
    description="Machine Learning service for cryptocurrency signal prediction",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# ENDPOINTS
# ============================================================

@app.get("/")
async def root():
    """Root endpoint - API info and quick links"""
    return {
        "service": "Cryzen ML Engine",
        "version": "1.0.0",
        "status": "running",
        "model_loaded": model_manager.model is not None,
        "endpoints": {
            "docs": "/docs",
            "health": "/health",
            "predict": "/predict",
            "retrain": "/retrain",
            "warmup": "/warmup"
        }
    }


@app.get("/debug/db")
async def debug_db():
    """Debug endpoint to check database connection"""
    from app.config import settings
    df = db_client.get_all_historical_data(product_id="BTC-USD")
    
    # Test feature computation
    if not df.empty:
        df_features = model_manager.compute_features(df.copy())
        df_features['label'] = model_manager.generate_labels(df_features)
        nan_counts = df_features.isna().sum().to_dict()
        before_dropna = len(df_features)
        df_clean = df_features.dropna()
        after_dropna = len(df_clean)
    else:
        nan_counts = {}
        before_dropna = 0
        after_dropna = 0
    
    return {
        "database_url": settings.DATABASE_URL,
        "db_client_url": db_client.database_url,
        "candle_count": len(df),
        "columns": list(df.columns) if not df.empty else [],
        "nan_counts": nan_counts,
        "before_dropna": before_dropna,
        "after_dropna": after_dropna
    }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint for liveness/readiness probes
    """
    db_connected = db_client.health_check()
    mlflow_connected = model_manager.mlflow_client is not None
    
    return HealthResponse(
        status="healthy",
        service=settings.SERVICE_NAME,
        db_connected=db_connected,
        database="connected" if db_connected else "disconnected",
        model_loaded=model_manager.model is not None,
        mlflow_connected=mlflow_connected,
        timestamp=datetime.now().isoformat()
    )


@app.get("/ready")
async def readiness_check():
    """Readiness probe - checks if service is ready to serve traffic"""
    if not db_client.health_check():
        raise HTTPException(status_code=503, detail="Database not ready")
    return {"status": "ready", "service": settings.SERVICE_NAME}


@app.get("/config")
async def get_config():
    """
    Get current model configuration - Compatible with frontend
    """
    return {
        "sma_short_window": settings.SMA_SHORT_WINDOW,
        "sma_long_window": settings.SMA_LONG_WINDOW,
        "min_candles_required": settings.MIN_CANDLES_REQUIRED,
        "model_version": "ml-engine-v1.0",
        "default_product_id": settings.DEFAULT_PRODUCT_ID,
        "ml_model_loaded": model_manager.model is not None,
        "mlflow_uri": settings.MLFLOW_TRACKING_URI
    }


@app.get("/predict", response_model=PredictResponse)
async def predict_get(product_id: Optional[str] = None):
    """
    GET endpoint for prediction - Compatible with frontend
    
    Args:
        product_id: Trading pair (default: BTC-USD)
    """
    product_id = product_id or settings.DEFAULT_PRODUCT_ID
    
    # Fetch OHLC data
    df = db_client.get_ohlc_data(
        product_id=product_id,
        limit=100
    )
    
    if df.empty:
        raise HTTPException(
            status_code=503,
            detail=f"No OHLC data available for {product_id}"
        )
    
    # Use ML if model loaded, otherwise SMA
    if model_manager.model is not None:
        result = model_manager.predict_ml(df)
    else:
        result = model_manager.predict_sma(df)
    
    # Get prediction details
    signal = result.get("signal", "HOLD")
    confidence = result.get("confidence", 0.0)
    price = result.get("current_price", 0.0)
    sma_short = result.get("sma_short", 0.0) or 0.0
    sma_long = result.get("sma_long", 0.0) or 0.0
    timestamp = result.get("timestamp", datetime.now().isoformat())
    
    # Save prediction to database for Superset visualization
    db_client.save_prediction(
        product_id=product_id,
        timestamp=timestamp,
        signal=signal,
        confidence=confidence,
        price=price,
        sma_short=sma_short,
        sma_long=sma_long,
        model_version="ml-engine-v1.0"
    )
    
    # Format response for frontend compatibility
    return PredictResponse(
        product_id=product_id,
        signal=signal,
        confidence=confidence,
        price=price,
        sma_short=sma_short,
        sma_long=sma_long,
        model_version="ml-engine-v1.0",
        candle_count=len(df),
        timestamp=timestamp,
        method=result.get("method"),
        probabilities=result.get("probabilities"),
        message=result.get("message")
    )


@app.post("/predict/advanced", response_model=PredictResponse)
async def predict_advanced(request: PredictRequest):
    """
    Advanced prediction endpoint with more options (POST)
    
    - **product_id**: Trading pair (default: BTC-USD)
    - **method**: Prediction method - 'sma', 'ml', or 'auto'
    - **candles**: Number of candles to fetch (default: 100)
    """
    product_id = request.product_id or settings.DEFAULT_PRODUCT_ID
    
    # Fetch OHLC data
    df = db_client.get_ohlc_data(
        product_id=product_id,
        limit=request.candles
    )
    
    if df.empty:
        return PredictResponse(
            product_id=product_id,
            signal="HOLD",
            confidence=0.0,
            price=0.0,
            sma_short=0.0,
            sma_long=0.0,
            model_version="ml-engine-v1.0",
            candle_count=0,
            timestamp=datetime.now().isoformat(),
            method="no_data",
            message="No OHLC data available in database"
        )
    
    # Choose prediction method
    method = request.method
    if method == "auto":
        method = "ml" if model_manager.model is not None else "sma"
    
    try:
        if method == "ml":
            result = model_manager.predict_ml(df)
        else:
            result = model_manager.predict_sma(df)
        
        return PredictResponse(
            product_id=product_id,
            signal=result.get("signal", "HOLD"),
            confidence=result.get("confidence", 0.0),
            price=result.get("current_price", 0.0),
            sma_short=result.get("sma_short", 0.0) or 0.0,
            sma_long=result.get("sma_long", 0.0) or 0.0,
            model_version="ml-engine-v1.0",
            candle_count=len(df),
            timestamp=result.get("timestamp", datetime.now().isoformat()),
            method=result.get("method"),
            probabilities=result.get("probabilities"),
            message=result.get("message")
        )
        
    except Exception as e:
        logger.error(f"Prediction error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/retrain", response_model=RetrainResponse)
async def retrain(
    request: Optional[RetrainRequest] = Body(default=None),
    background_tasks: BackgroundTasks = None
):
    """
    Retrain the ML model using CSV base data + new data from database
    
    - **product_id**: Trading pair to train on (default: BTC-USD)
    - **log_to_mlflow**: Whether to log to MLflow tracking server
    
    This merges historical CSV data with live database data to preserve
    base knowledge while learning from new data.
    Can be called with empty body for automated retraining (n8n/cron).
    """
    import pandas as pd
    import os
    
    # Handle empty request body (for n8n/cron calls)
    if request is None:
        request = RetrainRequest()
    
    product_id = request.product_id or settings.DEFAULT_PRODUCT_ID
    
    # Step 1: Load base CSV data (historical knowledge)
    csv_paths = [
        "data/COIN_stock_data.csv",
        "/app/data/COIN_stock_data.csv",
    ]
    
    df_csv = pd.DataFrame()
    for csv_path in csv_paths:
        if os.path.exists(csv_path):
            try:
                df_csv = pd.read_csv(csv_path)
                df_csv.columns = df_csv.columns.str.lower().str.strip()
                
                # Handle unnamed first column as date
                if 'unnamed: 0' in df_csv.columns:
                    df_csv = df_csv.rename(columns={'unnamed: 0': 'date'})
                
                # Standardize columns
                if 'adjclose' in df_csv.columns:
                    df_csv['close'] = df_csv['adjclose']
                
                # Add timestamp
                if 'date' in df_csv.columns:
                    df_csv['timestamp'] = pd.to_datetime(df_csv['date'])
                elif 'timestamp' not in df_csv.columns:
                    df_csv['timestamp'] = pd.date_range(end=datetime.now(), periods=len(df_csv), freq='D')
                
                # Ensure volume exists
                if 'volume' not in df_csv.columns:
                    df_csv['volume'] = 0
                
                # Select only needed columns
                df_csv = df_csv[['timestamp', 'open', 'high', 'low', 'close', 'volume']]
                df_csv = df_csv.dropna(subset=['open', 'high', 'low', 'close'])
                logger.info(f"Loaded {len(df_csv)} rows from CSV base data")
                break
            except Exception as e:
                logger.warning(f"Failed to load CSV {csv_path}: {e}")
                import traceback
                logger.warning(traceback.format_exc())
    
    # Step 2: Fetch live data from database
    df_db = db_client.get_all_historical_data(product_id=product_id)
    logger.info(f"Loaded {len(df_db)} rows from database")
    
    # Track counts for response message
    csv_count = len(df_csv) if not df_csv.empty else 0
    db_count = len(df_db) if not df_db.empty else 0
    
    # Step 3: Merge data (CSV first, then database - database is more recent)
    if not df_csv.empty and not df_db.empty:
        # Ensure both have same columns
        df_db = df_db[['timestamp', 'open', 'high', 'low', 'close', 'volume']]
        
        # Normalize timestamps - remove timezone info for comparison
        df_csv['timestamp'] = pd.to_datetime(df_csv['timestamp']).dt.tz_localize(None)
        df_db['timestamp'] = pd.to_datetime(df_db['timestamp']).dt.tz_localize(None)
        
        df_combined = pd.concat([df_csv, df_db], ignore_index=True)
        df_combined = df_combined.drop_duplicates(subset=['timestamp'], keep='last')
        df_combined = df_combined.sort_values('timestamp').reset_index(drop=True)
        logger.info(f"Combined data: {len(df_combined)} rows (CSV: {csv_count}, DB: {db_count})")
    elif not df_csv.empty:
        df_combined = df_csv
        logger.info(f"Using CSV data only: {len(df_combined)} rows")
    elif not df_db.empty:
        df_combined = df_db
        logger.info(f"Using database data only: {len(df_combined)} rows")
    else:
        return RetrainResponse(
            status="failed",
            message="No data available for training (neither CSV nor database)"
        )
    
    if len(df_combined) < 50:
        return RetrainResponse(
            status="failed",
            message=f"Insufficient data for training: {len(df_combined)} candles (need >= 50)"
        )
    
    try:
        # Train model with combined data
        metrics = model_manager.train(df_combined, log_to_mlflow=request.log_to_mlflow)
        
        # Save model locally for persistence
        model_manager.save_model_local()
        
        return RetrainResponse(
            status="success",
            accuracy=metrics["accuracy"],
            train_samples=metrics["train_samples"],
            test_samples=metrics["test_samples"],
            features=metrics["features"],
            message=f"Model trained with {len(df_combined)} samples (CSV: {csv_count}, DB: {db_count})"
        )
        
    except Exception as e:
        logger.error(f"Training error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return RetrainResponse(
            status="failed",
            message=str(e)
        )


@app.post("/warmup")
async def warmup_training(csv_path: Optional[str] = None):
    """
    Warm-up training using external dataset (e.g., Kaggle COIN data)
    
    This creates an initial model before real-time data is available.
    
    - **csv_path**: Path to CSV file with OHLC data (optional)
    """
    import pandas as pd
    
    # Default path for warmup data
    if csv_path is None:
        csv_path = "/app/data/COIN_stock_data.csv"
    
    try:
        # Try to load CSV
        if not pd.io.common.file_exists(csv_path):
            # Try alternative path
            csv_path = "data/COIN_stock_data.csv"
        
        df = pd.read_csv(csv_path)
        
        # Rename columns to match expected format
        column_mapping = {
            'open': 'open',
            'high': 'high', 
            'low': 'low',
            'close': 'close',
            'adjclose': 'close',  # Use adjusted close if no close
            'volume': 'volume'
        }
        
        # Standardize column names
        df.columns = df.columns.str.lower()
        
        # Ensure required columns exist
        required = ['open', 'high', 'low', 'close']
        if not all(col in df.columns for col in required):
            # Try using adjclose as close
            if 'adjclose' in df.columns and 'close' not in df.columns:
                df['close'] = df['adjclose']
        
        # Add timestamp if not present
        if 'timestamp' not in df.columns:
            if 'date' in df.columns:
                df['timestamp'] = pd.to_datetime(df['date'])
            elif df.index.name and 'date' in df.index.name.lower():
                df['timestamp'] = df.index
            else:
                df['timestamp'] = pd.date_range(end=datetime.now(), periods=len(df), freq='D')
        
        # Ensure volume exists
        if 'volume' not in df.columns:
            df['volume'] = 0
        
        logger.info(f"Loaded warmup data: {len(df)} rows")
        
        # Train model
        metrics = model_manager.train(df, log_to_mlflow=True)
        
        # Save locally
        model_manager.save_model_local()
        
        return {
            "status": "success",
            "message": "Warmup training completed",
            "data_rows": len(df),
            "accuracy": metrics["accuracy"],
            "features": metrics["features"]
        }
        
    except FileNotFoundError:
        raise HTTPException(
            status_code=404, 
            detail=f"Warmup data file not found: {csv_path}"
        )
    except Exception as e:
        logger.error(f"Warmup training error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/model/info")
async def model_info():
    """Get information about the currently loaded model"""
    return {
        "model_loaded": model_manager.model is not None,
        "scaler_loaded": model_manager.scaler is not None,
        "model_type": type(model_manager.model).__name__ if model_manager.model else None,
        "mlflow_tracking_uri": settings.MLFLOW_TRACKING_URI,
        "mlflow_experiment": settings.MLFLOW_EXPERIMENT_NAME,
        "model_name": settings.MODEL_NAME,
        "parameters": {
            "sma_short_window": settings.SMA_SHORT_WINDOW,
            "sma_long_window": settings.SMA_LONG_WINDOW,
            "min_candles_required": settings.MIN_CANDLES_REQUIRED
        }
    }


@app.post("/model/load")
async def load_model(source: str = "local", version: str = "latest"):
    """
    Load model from specified source
    
    - **source**: 'local' or 'mlflow'
    - **version**: Model version (for MLflow)
    """
    if source == "local":
        success = model_manager.load_model_local()
    elif source == "mlflow":
        success = model_manager.load_model_from_mlflow(version=version)
    else:
        raise HTTPException(status_code=400, detail="Invalid source. Use 'local' or 'mlflow'")
    
    if success:
        return {"status": "success", "message": f"Model loaded from {source}"}
    else:
        raise HTTPException(status_code=404, detail=f"Could not load model from {source}")


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=True
    )
