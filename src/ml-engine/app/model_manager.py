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

urllib3.util.retry.Retry.DEFAULT = urllib3.util.retry.Retry(
    total=1, 
    backoff_factor=0.1,
    status_forcelist=[500, 502, 503, 504]
)

from app.config import settings

logger = logging.getLogger(__name__)


class ModelManager:
    
    SIGNAL_MAP = {0: "SELL", 1: "HOLD", 2: "BUY"}
    SIGNAL_REVERSE_MAP = {"SELL": 0, "HOLD": 1, "BUY": 2}
    
    def __init__(self):
        self.model: Optional[LogisticRegression] = None
        self.scaler: Optional[StandardScaler] = None
        self.mlflow_client: Optional[MlflowClient] = None
        self._setup_mlflow()
    
    def _setup_mlflow(self):
        try:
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
        df = df.copy()
        
        df['sma_short'] = df['close'].rolling(window=settings.SMA_SHORT_WINDOW).mean()
        df['sma_long'] = df['close'].rolling(window=settings.SMA_LONG_WINDOW).mean()
        
        df['sma_diff'] = df['sma_short'] - df['sma_long']
        df['sma_diff_pct'] = df['sma_diff'] / df['close'] * 100
        
        df['roc_5'] = df['close'].pct_change(periods=5) * 100
        df['roc_10'] = df['close'].pct_change(periods=10) * 100
        
        df['volatility'] = df['close'].rolling(window=10).std() / df['close'] * 100
        
        df['price_position'] = (df['close'] - df['low']) / (df['high'] - df['low'] + 1e-8)
        
        if 'volume' in df.columns and df['volume'].notna().any() and (df['volume'] != 0).any():
            df['volume_change'] = df['volume'].pct_change().fillna(0) * 100
        else:
            df['volume_change'] = 0.0
        
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / (loss + 1e-8)
        df['rsi'] = 100 - (100 / (1 + rs))
        
        return df
    
    def generate_labels(self, df: pd.DataFrame, threshold: float = 0.5) -> pd.Series:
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
        df = self.compute_features(df)
        
        df['label'] = self.generate_labels(df)
        
        df = df.dropna()
        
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
        logger.info("Starting model training...")
        
        X, y, feature_names = self.prepare_training_data(df)
        
        if len(X) < 50:
            raise ValueError(f"Insufficient data for training: {len(X)} samples (need >= 50)")
        
        unique, counts = np.unique(y, return_counts=True)
        min_class_count = min(counts)
        
        use_stratify = min_class_count >= 2
        
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, 
            test_size=settings.TRAIN_TEST_SPLIT,
            random_state=settings.RANDOM_STATE,
            stratify=y if use_stratify else None
        )
        
        self.scaler = StandardScaler()
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_test_scaled = self.scaler.transform(X_test)
        
        self.model = LogisticRegression(
            multi_class='multinomial',
            solver='lbfgs',
            max_iter=1000,
            random_state=settings.RANDOM_STATE
        )
        self.model.fit(X_train_scaled, y_train)
        
        y_pred = self.model.predict(X_test_scaled)
        accuracy = accuracy_score(y_test, y_pred)
        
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
        with mlflow.start_run(run_name=f"train_{datetime.now().strftime('%Y%m%d_%H%M%S')}"):
            mlflow.log_param("sma_short_window", settings.SMA_SHORT_WINDOW)
            mlflow.log_param("sma_long_window", settings.SMA_LONG_WINDOW)
            mlflow.log_param("model_type", "LogisticRegression")
            mlflow.log_param("features", ",".join(feature_names))
            
            mlflow.log_metric("accuracy", metrics["accuracy"])
            mlflow.log_metric("train_samples", metrics["train_samples"])
            mlflow.log_metric("test_samples", metrics["test_samples"])
            
            from mlflow.models.signature import infer_signature
            
            sample_input = pd.DataFrame(
                [[0.0] * len(feature_names)], 
                columns=feature_names
            )
            signature = infer_signature(sample_input, ["HOLD"])
            
            mlflow.sklearn.log_model(
                self.model,
                "model",
                signature=signature,
                registered_model_name=settings.MODEL_NAME
            )
            
            mlflow.log_artifact(self._save_scaler_temp())
            
            logger.info(f"Model logged to MLflow and registered as '{settings.MODEL_NAME}'")
    
    def _save_scaler_temp(self) -> str:
        temp_path = "/tmp/scaler.joblib"
        joblib.dump(self.scaler, temp_path)
        return temp_path
    
    def predict_sma(self, df: pd.DataFrame) -> Dict[str, Any]:
        if len(df) < settings.MIN_CANDLES_REQUIRED:
            return {
                "signal": "HOLD",
                "confidence": 0.0,
                "method": "insufficient_data",
                "message": f"Need {settings.MIN_CANDLES_REQUIRED} candles, got {len(df)}"
            }
        
        df = df.copy()
        df['sma_short'] = df['close'].rolling(window=settings.SMA_SHORT_WINDOW).mean()
        df['sma_long'] = df['close'].rolling(window=settings.SMA_LONG_WINDOW).mean()
        
        latest = df.iloc[-1]
        prev = df.iloc[-2] if len(df) > 1 else latest
        
        sma_short = latest['sma_short']
        sma_long = latest['sma_long']
        
        if pd.isna(sma_short) or pd.isna(sma_long):
            signal = "HOLD"
            confidence = 0.0
        else:
            diff_pct = (sma_short - sma_long) / sma_long * 100
            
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
        
        df = self.compute_features(df)
        
        feature_cols = [
            'sma_diff_pct', 'roc_5', 'roc_10', 'volatility',
            'price_position', 'volume_change', 'rsi'
        ]
        
        latest = df.iloc[-1]
        
        if latest[feature_cols].isna().any():
            logger.warning("Features contain NaN, falling back to SMA")
            return self.predict_sma(df)
        
        X = latest[feature_cols].values.reshape(1, -1)
        X_scaled = self.scaler.transform(X)
        
        prediction = self.model.predict(X_scaled)[0]
        probabilities = self.model.predict_proba(X_scaled)[0]
        
        signal = self.SIGNAL_MAP.get(prediction, "HOLD")
        confidence = float(max(probabilities))
        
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
        if not self._check_mlflow_reachable():
            logger.info("MLflow not reachable, skipping MLflow model load")
            return False
            
        try:
            if version == "latest":
                model_uri = f"models:/{settings.MODEL_NAME}/latest"
            else:
                model_uri = f"models:/{settings.MODEL_NAME}/{version}"
            
            self.model = mlflow.sklearn.load_model(model_uri)
            
            logger.info(f"Loaded model from MLflow: {model_uri}")
            return True
            
        except Exception as e:
            logger.warning(f"Could not load model from MLflow: {e}")
            return False
    
    def save_model_local(self, path: str = "models/"):
        os.makedirs(path, exist_ok=True)
        
        if self.model:
            joblib.dump(self.model, f"{path}/model.joblib")
        if self.scaler:
            joblib.dump(self.scaler, f"{path}/scaler.joblib")
        
        logger.info(f"Model saved locally to {path}")
    
    def load_model_local(self, path: str = "models/") -> bool:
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


model_manager = ModelManager()
