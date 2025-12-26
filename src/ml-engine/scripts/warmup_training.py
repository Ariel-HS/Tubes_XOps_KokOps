import argparse
import pandas as pd
import numpy as np
import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.model_manager import ModelManager
from app.config import settings


def load_kaggle_data(csv_path: str) -> pd.DataFrame:
    print(f"Loading data from: {csv_path}"))
    
    df = pd.read_csv(csv_path)
    
    df.columns = df.columns.str.lower().str.strip()
    
    print(f"Original columns: {df.columns.tolist()}")
    print(f"Original shape: {df.shape}")
    
    if 'unnamed: 0' in df.columns:
        df = df.rename(columns={'unnamed: 0': 'date'})
    
    if 'date' in df.columns:
        df['timestamp'] = pd.to_datetime(df['date'])
    elif 'timestamp' in df.columns:
        df['timestamp'] = pd.to_datetime(df['timestamp'])
    else:
        df['timestamp'] = pd.date_range(end=datetime.now(), periods=len(df), freq='D')
    
    if 'adjclose' in df.columns:
        df['close'] = df['adjclose']
    
    required_cols = ['timestamp', 'open', 'high', 'low', 'close']
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"Missing required column: {col}")
    
    if 'volume' not in df.columns:
        df['volume'] = 0
    
    if 'trade_count' not in df.columns:
        df['trade_count'] = 0
    
    df = df.sort_values('timestamp').reset_index(drop=True)
    
    df = df[['timestamp', 'open', 'high', 'low', 'close', 'volume', 'trade_count']]
    
    df = df.dropna(subset=['open', 'high', 'low', 'close'])
    
    print(f"Processed shape: {df.shape}")
    print(f"Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")
    print(f"Price range: ${df['close'].min():.2f} - ${df['close'].max():.2f}")
    
    return df


def warmup_train(
    csv_path: str,
    mlflow_uri: str = None,
    save_local: bool = True,
    model_dir: str = "models"
) -> dict:
    print("=" * 60)
    print("CRYZEN ML ENGINE - WARMUP TRAINING")
    print("=" * 60)
    
    df = load_kaggle_data(csv_path)
    
    manager = ModelManager()
    
    if mlflow_uri:
        import mlflow
        mlflow.set_tracking_uri(mlflow_uri)
        print(f"MLflow tracking URI: {mlflow_uri}")
    
    print("\nTraining model...")
    print(f"  - SMA short window: {settings.SMA_SHORT_WINDOW}")
    print(f"  - SMA long window: {settings.SMA_LONG_WINDOW}")
    
    try:
        try:
            metrics = manager.train(df, log_to_mlflow=True)
            print("\n✓ Model logged to MLflow")
        except Exception as e:
            print(f"\n⚠ MLflow logging failed: {e}")
            print("  Training without MLflow logging...")
            metrics = manager.train(df, log_to_mlflow=False)
        
        print("\nTraining Results:")
        print(f"  - Accuracy: {metrics['accuracy']:.4f}")
        print(f"  - Train samples: {metrics['train_samples']}")
        print(f"  - Test samples: {metrics['test_samples']}")
        print(f"  - Features: {', '.join(metrics['features'])}")
        
        if save_local:
            os.makedirs(model_dir, exist_ok=True)
            manager.save_model_local(model_dir)
            print(f"\n✓ Model saved to {model_dir}/")
        
        print("\nTesting prediction on latest data...")
        result = manager.predict_ml(df)
        print(f"  - Signal: {result['signal']}")
        print(f"  - Confidence: {result['confidence']:.4f}")
        print(f"  - Method: {result['method']}")
        
        print("\n" + "=" * 60)
        print("WARMUP TRAINING COMPLETED SUCCESSFULLY!")
        print("=" * 60)
        
        return metrics
        
    except Exception as e:
        print(f"\n✗ Training failed: {e}")
        raise


def main():
    parser = argparse.ArgumentParser(
        description="Warmup training for Cryzen ML Engine"
    )
    parser.add_argument(
        "--csv", 
        type=str, 
        required=True,
        help="Path to CSV file with OHLC data"
    )
    parser.add_argument(
        "--mlflow-uri",
        type=str,
        default=None,
        help="MLflow tracking URI (default: from config)"
    )
    parser.add_argument(
        "--model-dir",
        type=str,
        default="models",
        help="Directory to save model (default: models/)"
    )
    parser.add_argument(
        "--no-local-save",
        action="store_true",
        help="Don't save model locally"
    )
    
    args = parser.parse_args()
    
    warmup_train(
        csv_path=args.csv,
        mlflow_uri=args.mlflow_uri,
        save_local=not args.no_local_save,
        model_dir=args.model_dir
    )


def run_warmup_training(csv_path: str = None, model_dir: str = "models") -> dict:
    import os
    
    if csv_path is None:
        possible_paths = [
            "data/COIN_stock_data.csv",
            "/app/data/COIN_stock_data.csv",
            os.path.join(os.path.dirname(os.path.dirname(__file__)), "data/COIN_stock_data.csv")
        ]
        for path in possible_paths:
            if os.path.exists(path):
                csv_path = path
                break
        
        if csv_path is None:
            return {"status": "error", "message": "CSV file not found"}
    
    try:
        df = load_kaggle_data(csv_path)
        
        manager = ModelManager()
        
        metrics = manager.train(df, log_to_mlflow=False)
        
        os.makedirs(model_dir, exist_ok=True)
        manager.save_model_local(model_dir)
        
        return {
            "status": "success",
            "accuracy": metrics["accuracy"],
            "train_samples": metrics["train_samples"],
            "test_samples": metrics["test_samples"],
            "features": metrics["features"],
            "message": f"Trained from {csv_path} with {len(df)} rows"
        }
        
    except Exception as e:
        return {"status": "error", "message": str(e)}


if __name__ == "__main__":
    main()
