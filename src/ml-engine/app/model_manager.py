"""
Model Manager - Handles ML model training, prediction, and MLflow integration
"""
import pandas as pd
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report
import mlflow
import mlflow.sklearn
from mlflow.tracking import MlflowClient
import joblib
import logging
from typing import Tuple, Dict, Any, Optional
from datetime import datetime
import os
import socket
import urllib3

# Disable excessive retries for MLflow when offline
urllib3.util.retry.Retry.DEFAULT = urllib3.util.retry.Retry(
    total=1, 
    backoff_factor=0.1,
    status_forcelist=[500, 502, 503, 504]
)

from app.config import settings

logger = logging.getLogger(__name__)


class ModelManager:
    """
    Manages ML models for crypto signal prediction.
    Integrates with MLflow for tracking and model registry.
    """
    
    SIGNAL_MAP = {0: "SELL", 1: "HOLD", 2: "BUY"}
    SIGNAL_REVERSE_MAP = {"SELL": 0, "HOLD": 1, "BUY": 2}
    
    def __init__(self):
        self.model: Optional[LogisticRegression] = None
        self.scaler: Optional[StandardScaler] = None
        self.mlflow_client: Optional[MlflowClient] = None
        self._setup_mlflow()
    
    def _setup_mlflow(self):
        """Initialize MLflow tracking"""
        try:
            # Quick check if MLflow is reachable
            if not self._check_mlflow_reachable():
                logger.warning("MLflow not reachable, running in offline mode")
                self.mlflow_client = None
                return
                
            mlflow.set_tracking_uri(settings.MLFLOW_TRACKING_URI)
            mlflow.set_experiment(settings.MLFLOW_EXPERIMENT_NAME)
            self.mlflow_client = MlflowClient()
            logger.info(f"MLflow configured: {settings.MLFLOW_TRACKING_URI}")
        except Exception as e:
            logger.warning(f"MLflow setup failed (will work offline): {e}")
            self.mlflow_client = None
    
    def _check_mlflow_reachable(self, timeout: float = 2.0) -> bool:
        """Quick check if MLflow server is reachable"""
        try:
            # Parse URI
            uri = settings.MLFLOW_TRACKING_URI
            if "://" in uri:
                uri = uri.split("://")[1]
            host = uri.split(":")[0]
            port = int(uri.split(":")[1].split("/")[0]) if ":" in uri else 5000
            
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            result = sock.connect_ex((host, port))
            sock.close()
            return result == 0
        except Exception:
            return False
    
    def compute_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute technical indicators as features
        
        Features:
        - SMA short/long and crossover
        - Price momentum (ROC)
        - Volatility (rolling std)
        - RSI-like indicator
        """
        df = df.copy()
        
        # Simple Moving Averages
        df['sma_short'] = df['close'].rolling(window=settings.SMA_SHORT_WINDOW).mean()
        df['sma_long'] = df['close'].rolling(window=settings.SMA_LONG_WINDOW).mean()
        
        # SMA Crossover signal
        df['sma_diff'] = df['sma_short'] - df['sma_long']
        df['sma_diff_pct'] = df['sma_diff'] / df['close'] * 100
        
        # Price momentum (Rate of Change)
        df['roc_5'] = df['close'].pct_change(periods=5) * 100
        df['roc_10'] = df['close'].pct_change(periods=10) * 100
        
        # Volatility
        df['volatility'] = df['close'].rolling(window=10).std() / df['close'] * 100
        
        # Price position relative to range
        df['price_position'] = (df['close'] - df['low']) / (df['high'] - df['low'] + 1e-8)
        
        # Volume change (handle zero volume gracefully)
        if 'volume' in df.columns and df['volume'].notna().any() and (df['volume'] != 0).any():
            df['volume_change'] = df['volume'].pct_change().fillna(0) * 100
        else:
            df['volume_change'] = 0.0
        
        # RSI-like momentum
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / (loss + 1e-8)
        df['rsi'] = 100 - (100 / (1 + rs))
        
        return df
    
    def generate_labels(self, df: pd.DataFrame, threshold: float = 0.5) -> pd.Series:
        """
        Generate trading signal labels based on future price movement
        
        Args:
            df: DataFrame with 'close' prices
            threshold: Percentage threshold for buy/sell signals
            
        Returns:
            Series with labels: 0=SELL, 1=HOLD, 2=BUY
        """
        # Future return (next candle)
        future_return = df['close'].pct_change(periods=-1).shift(-1) * 100
        
        labels = pd.Series(index=df.index, dtype=int)
        labels[future_return > threshold] = 2   # BUY
        labels[future_return < -threshold] = 0  # SELL
        labels[(future_return >= -threshold) & (future_return <= threshold)] = 1  # HOLD
        
        return labels
    
    def prepare_training_data(
        self, 
        df: pd.DataFrame
    ) -> Tuple[np.ndarray, np.ndarray, list]:
        """
        Prepare features and labels for training
        
        Returns:
            X: Feature matrix
            y: Labels
            feature_names: List of feature column names
        """
        # Compute features
        df = self.compute_features(df)
        
        # Generate labels
        df['label'] = self.generate_labels(df)
        
        # Drop NaN rows
        df = df.dropna()
        
        # Select feature columns
        feature_cols = [
            'sma_diff_pct', 'roc_5', 'roc_10', 'volatility',
            'price_position', 'volume_change', 'rsi'
        ]
        
        X = df[feature_cols].values
        y = df['label'].values
        
        return X, y, feature_cols
    
    def train(
        self, 
        df: pd.DataFrame,
        log_to_mlflow: bool = True
    ) -> Dict[str, Any]:
        """
        Train a Logistic Regression model for signal prediction
        
        Args:
            df: DataFrame with OHLC data
            log_to_mlflow: Whether to log to MLflow
            
        Returns:
            Training metrics and model info
        """
        logger.info("Starting model training...")
        
        # Prepare data
        X, y, feature_names = self.prepare_training_data(df)
        
        if len(X) < 50:
            raise ValueError(f"Insufficient data for training: {len(X)} samples (need >= 50)")
        
        # Check class distribution for stratification
        unique, counts = np.unique(y, return_counts=True)
        min_class_count = min(counts)
        
        # Only use stratify if all classes have enough samples
        use_stratify = min_class_count >= 2
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, 
            test_size=settings.TRAIN_TEST_SPLIT,
            random_state=settings.RANDOM_STATE,
            stratify=y if use_stratify else None
        )
        
        # Scale features
        self.scaler = StandardScaler()
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_test_scaled = self.scaler.transform(X_test)
        
        # Train model
        self.model = LogisticRegression(
            multi_class='multinomial',
            solver='lbfgs',
            max_iter=1000,
            random_state=settings.RANDOM_STATE
        )
        self.model.fit(X_train_scaled, y_train)
        
        # Evaluate
        y_pred = self.model.predict(X_test_scaled)
        accuracy = accuracy_score(y_test, y_pred)
        
        # Class distribution
        train_dist = pd.Series(y_train).value_counts().to_dict()
        test_dist = pd.Series(y_test).value_counts().to_dict()
        
        metrics = {
            "accuracy": accuracy,
            "train_samples": len(X_train),
            "test_samples": len(X_test),
            "train_distribution": {self.SIGNAL_MAP.get(k, k): v for k, v in train_dist.items()},
            "test_distribution": {self.SIGNAL_MAP.get(k, k): v for k, v in test_dist.items()},
            "features": feature_names
        }
        
        logger.info(f"Training complete. Accuracy: {accuracy:.4f}")
        
        # Log to MLflow
        if log_to_mlflow:
            try:
                self._log_to_mlflow(metrics, feature_names)
            except Exception as e:
                logger.warning(f"MLflow logging failed: {e}")
        
        return metrics
    
    def _log_to_mlflow(self, metrics: Dict, feature_names: list):
        """Log training run and register model to MLflow"""
        with mlflow.start_run(run_name=f"train_{datetime.now().strftime('%Y%m%d_%H%M%S')}"):
            # Log parameters
            mlflow.log_param("sma_short_window", settings.SMA_SHORT_WINDOW)
            mlflow.log_param("sma_long_window", settings.SMA_LONG_WINDOW)
            mlflow.log_param("model_type", "LogisticRegression")
            mlflow.log_param("features", ",".join(feature_names))
            
            # Log metrics
            mlflow.log_metric("accuracy", metrics["accuracy"])
            mlflow.log_metric("train_samples", metrics["train_samples"])
            mlflow.log_metric("test_samples", metrics["test_samples"])
            
            # Log model with signature
            from mlflow.models.signature import infer_signature
            
            # Create sample input for signature
            sample_input = pd.DataFrame(
                [[0.0] * len(feature_names)], 
                columns=feature_names
            )
            signature = infer_signature(sample_input, ["HOLD"])
            
            # Log sklearn model
            mlflow.sklearn.log_model(
                self.model,
                "model",
                signature=signature,
                registered_model_name=settings.MODEL_NAME
            )
            
            # Also save scaler
            mlflow.log_artifact(self._save_scaler_temp())
            
            logger.info(f"Model logged to MLflow and registered as '{settings.MODEL_NAME}'")
    
    def _save_scaler_temp(self) -> str:
        """Save scaler to temp file and return path"""
        temp_path = "/tmp/scaler.joblib"
        joblib.dump(self.scaler, temp_path)
        return temp_path
    
    def predict_sma(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Simple SMA crossover prediction (no ML model needed)
        
        Args:
            df: DataFrame with OHLC data
            
        Returns:
            Prediction result with signal and metadata
        """
        if len(df) < settings.MIN_CANDLES_REQUIRED:
            return {
                "signal": "HOLD",
                "confidence": 0.0,
                "method": "insufficient_data",
                "message": f"Need {settings.MIN_CANDLES_REQUIRED} candles, got {len(df)}"
            }
        
        # Compute SMAs
        df = df.copy()
        df['sma_short'] = df['close'].rolling(window=settings.SMA_SHORT_WINDOW).mean()
        df['sma_long'] = df['close'].rolling(window=settings.SMA_LONG_WINDOW).mean()
        
        # Get latest values
        latest = df.iloc[-1]
        prev = df.iloc[-2] if len(df) > 1 else latest
        
        sma_short = latest['sma_short']
        sma_long = latest['sma_long']
        
        # Determine signal based on SMA crossover
        if pd.isna(sma_short) or pd.isna(sma_long):
            signal = "HOLD"
            confidence = 0.0
        else:
            diff_pct = (sma_short - sma_long) / sma_long * 100
            
            # Check for crossover
            prev_diff = prev['sma_short'] - prev['sma_long'] if not pd.isna(prev['sma_short']) else 0
            
            if sma_short > sma_long and prev_diff <= 0:
                signal = "BUY"
                confidence = min(abs(diff_pct) / 2, 1.0)
            elif sma_short < sma_long and prev_diff >= 0:
                signal = "SELL"
                confidence = min(abs(diff_pct) / 2, 1.0)
            elif sma_short > sma_long:
                signal = "BUY"
                confidence = min(abs(diff_pct) / 5, 0.7)
            elif sma_short < sma_long:
                signal = "SELL"
                confidence = min(abs(diff_pct) / 5, 0.7)
            else:
                signal = "HOLD"
                confidence = 0.5
        
        return {
            "signal": signal,
            "confidence": round(confidence, 4),
            "method": "sma_crossover",
            "sma_short": round(sma_short, 2) if not pd.isna(sma_short) else None,
            "sma_long": round(sma_long, 2) if not pd.isna(sma_long) else None,
            "current_price": round(float(latest['close']), 2),
            "timestamp": str(latest.get('timestamp', datetime.now()))
        }
    
    def predict_ml(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        ML-based prediction using trained Logistic Regression model
        
        Args:
            df: DataFrame with OHLC data
            
        Returns:
            Prediction result with signal, confidence, and probabilities
        """
        if self.model is None or self.scaler is None:
            logger.warning("ML model not loaded, falling back to SMA")
            return self.predict_sma(df)
        
        if len(df) < settings.MIN_CANDLES_REQUIRED:
            return {
                "signal": "HOLD",
                "confidence": 0.0,
                "method": "insufficient_data",
                "message": f"Need {settings.MIN_CANDLES_REQUIRED} candles, got {len(df)}"
            }
        
        # Compute features
        df = self.compute_features(df)
        
        feature_cols = [
            'sma_diff_pct', 'roc_5', 'roc_10', 'volatility',
            'price_position', 'volume_change', 'rsi'
        ]
        
        # Get latest row
        latest = df.iloc[-1]
        
        # Check for NaN
        if latest[feature_cols].isna().any():
            logger.warning("Features contain NaN, falling back to SMA")
            return self.predict_sma(df)
        
        # Prepare features
        X = latest[feature_cols].values.reshape(1, -1)
        X_scaled = self.scaler.transform(X)
        
        # Predict
        prediction = self.model.predict(X_scaled)[0]
        probabilities = self.model.predict_proba(X_scaled)[0]
        
        signal = self.SIGNAL_MAP.get(prediction, "HOLD")
        confidence = float(max(probabilities))
        
        # Build probabilities dict based on actual model classes
        # Model might not have all 3 classes if training data was limited
        prob_dict = {"SELL": 0.0, "HOLD": 0.0, "BUY": 0.0}
        for i, cls in enumerate(self.model.classes_):
            signal_name = self.SIGNAL_MAP.get(cls, "HOLD")
            prob_dict[signal_name] = round(float(probabilities[i]), 4)
        
        return {
            "signal": signal,
            "confidence": round(confidence, 4),
            "method": "logistic_regression",
            "probabilities": prob_dict,
            "current_price": round(float(latest['close']), 2),
            "timestamp": str(latest.get('timestamp', datetime.now()))
        }
    
    def load_model_from_mlflow(self, version: str = "latest") -> bool:
        """
        Load model from MLflow registry
        
        Args:
            version: Model version ('latest' or specific version number)
            
        Returns:
            True if successful, False otherwise
        """
        # Quick check - skip if MLflow not available
        if not self._check_mlflow_reachable():
            logger.info("MLflow not reachable, skipping MLflow model load")
            return False
            
        try:
            if version == "latest":
                model_uri = f"models:/{settings.MODEL_NAME}/latest"
            else:
                model_uri = f"models:/{settings.MODEL_NAME}/{version}"
            
            self.model = mlflow.sklearn.load_model(model_uri)
            
            # Try to load scaler from artifacts
            # This is a simplified approach - in production you'd store scaler properly
            logger.info(f"Loaded model from MLflow: {model_uri}")
            return True
            
        except Exception as e:
            logger.warning(f"Could not load model from MLflow: {e}")
            return False
    
    def save_model_local(self, path: str = "models/"):
        """Save model and scaler locally"""
        os.makedirs(path, exist_ok=True)
        
        if self.model:
            joblib.dump(self.model, f"{path}/model.joblib")
        if self.scaler:
            joblib.dump(self.scaler, f"{path}/scaler.joblib")
        
        logger.info(f"Model saved locally to {path}")
    
    def load_model_local(self, path: str = "models/") -> bool:
        """Load model and scaler from local files"""
        try:
            model_path = f"{path}/model.joblib"
            scaler_path = f"{path}/scaler.joblib"
            
            if os.path.exists(model_path):
                self.model = joblib.load(model_path)
            if os.path.exists(scaler_path):
                self.scaler = joblib.load(scaler_path)
            
            if self.model is not None:
                logger.info(f"Model loaded from {path}")
                return True
            return False
            
        except Exception as e:
            logger.error(f"Failed to load local model: {e}")
            return False


# Singleton instance
model_manager = ModelManager()
