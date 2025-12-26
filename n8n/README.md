# KokOps ML Pipeline - Documentation

## 📊 Arsitektur & Aliran Data

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                              KOKOPS ML PIPELINE                                      │
└─────────────────────────────────────────────────────────────────────────────────────┘

┌──────────────┐    WebSocket     ┌──────────────┐    Kafka      ┌──────────────────┐
│   Coinbase   │ ───────────────► │  Ingestion   │ ───────────►  │    Processing    │
│   Exchange   │   Real-time      │   Service    │  btc-ticks    │     Service      │
│              │   BTC-USD ticks  │  (port 8002) │   topic       │   (port 8003)    │
└──────────────┘                  └──────────────┘               └────────┬─────────┘
                                                                          │
                                                                          │ OHLC Candles
                                                                          │ (1-minute)
                                                                          ▼
┌──────────────┐                  ┌──────────────┐               ┌──────────────────┐
│   Frontend   │ ◄─────────────── │  ML Engine   │ ◄──────────── │    PostgreSQL    │
│   (Vite)     │   /predict API   │  (port 8004) │   Training    │   (port 5434)    │
│  port 5173   │                  │              │   Data        │                  │
└──────────────┘                  └──────┬───────┘               └──────────────────┘
                                         │
                                         │ Log metrics
                                         ▼
┌──────────────┐                  ┌──────────────┐
│     n8n      │ ───────────────► │    MLflow    │
│  Scheduler   │   /retrain       │  (port 5000) │
│  (port 5678) │   setiap 2 menit │              │
└──────────────┘                  └──────────────┘
```

---

## 🔄 Aliran Data Detail

### 1. **Data Ingestion** (Real-time dari Coinbase)
```
Coinbase WebSocket → Ingestion Service → Kafka Topic (btc-ticks)
```
- Ingestion service connect ke Coinbase Exchange via WebSocket
- Menerima tick data BTC-USD secara real-time (setiap ada transaksi)
- Publish ke Kafka topic `btc-ticks`

### 2. **Data Processing** (Aggregasi OHLC)
```
Kafka Topic → Processing Service → PostgreSQL (ohlc_candles table)
```
- Consume tick data dari Kafka
- Agregasi menjadi OHLC candles (Open, High, Low, Close) per 1 menit
- Simpan ke PostgreSQL database

### 3. **ML Training & Prediction**
```
CSV Base Data + PostgreSQL Live Data → ML Engine → Model (model.joblib)
```
- **Base Model**: Di-train dari `data/COIN_stock_data.csv` (802 rows historical)
- **Retrain**: Menggabungkan CSV + live data dari database
- **Prediction**: Menggunakan model untuk prediksi signal (BUY/HOLD/SELL)

### 4. **Auto Retraining** (n8n Scheduler)
```
n8n (every 2 min) → POST /retrain → ML Engine → MLflow (log experiment)
```
- n8n trigger setiap 2 menit
- Call endpoint `/retrain` di ML Engine
- Model di-train ulang dengan data terbaru
- Metrics di-log ke MLflow

---

## 📁 File yang Diubah & Alasannya

### 1. `src/ml-engine/app/model_manager.py`

**Perubahan**: Fix `predict_ml()` untuk handle model dengan kurang dari 3 class

```python
# SEBELUM - Error jika model hanya punya 2 class
"probabilities": {
    "SELL": round(float(probabilities[0]), 4),
    "HOLD": round(float(probabilities[1]), 4),
    "BUY": round(float(probabilities[2]), 4)  # IndexError!
}

# SESUDAH - Dynamic berdasarkan class yang ada di model
prob_dict = {"SELL": 0.0, "HOLD": 0.0, "BUY": 0.0}
for i, cls in enumerate(self.model.classes_):
    signal_name = self.SIGNAL_MAP.get(cls, "HOLD")
    prob_dict[signal_name] = round(float(probabilities[i]), 4)
```

**Alasan**: Model yang di-train dengan data terbatas mungkin tidak punya semua 3 class (SELL, HOLD, BUY). Fix ini memastikan prediction tetap jalan.

---

### 2. `src/ml-engine/main.py`

#### A. **Startup Logic** - Pastikan base model dari CSV

```python
# Verify model has all 3 classes (SELL, HOLD, BUY)
if loaded and model_manager.model is not None:
    num_classes = len(model_manager.model.classes_)
    if num_classes < 3:
        logger.warning(f"Model only has {num_classes} classes, retraining from CSV...")
        loaded = False

if not loaded:
    # Train from CSV to ensure full 3-class model
    from scripts.warmup_training import run_warmup_training
    result = run_warmup_training()
```

**Alasan**: Saat startup, jika model yang ada hanya punya 2 class, otomatis retrain dari CSV untuk memastikan model punya pengetahuan lengkap.

#### B. **Retrain Endpoint** - Gabungkan CSV + Database

```python
@app.post("/retrain")
async def retrain(...):
    # Step 1: Load base CSV data (historical knowledge)
    df_csv = pd.read_csv("data/COIN_stock_data.csv")  # 802 rows
    
    # Step 2: Fetch live data from database  
    df_db = db_client.get_all_historical_data()  # ~160+ rows
    
    # Step 3: Merge data
    # Normalize timestamps (remove timezone untuk comparison)
    df_csv['timestamp'] = pd.to_datetime(df_csv['timestamp']).dt.tz_localize(None)
    df_db['timestamp'] = pd.to_datetime(df_db['timestamp']).dt.tz_localize(None)
    
    df_combined = pd.concat([df_csv, df_db], ignore_index=True)
    # Total: ~962 samples untuk training
```

**Alasan**: 
- **SEBELUM**: `/retrain` hanya pakai data database → base knowledge dari CSV hilang
- **SESUDAH**: Gabungkan CSV + database → model tetap punya historical knowledge + learn dari data baru

---

### 3. `src/ml-engine/scripts/warmup_training.py`

**Perubahan**: Tambah fungsi `run_warmup_training()` yang callable dari startup

```python
def run_warmup_training(csv_path: str = None, model_dir: str = "models") -> dict:
    """Run warmup training - callable from main.py at startup"""
    # Auto-detect CSV path
    possible_paths = [
        "data/COIN_stock_data.csv",
        "/app/data/COIN_stock_data.csv",
        os.path.join(os.path.dirname(...), "data/COIN_stock_data.csv")
    ]
    # ... training logic
    return {"status": "success", "accuracy": metrics["accuracy"], ...}
```

**Alasan**: Fungsi ini dipanggil saat startup jika tidak ada model valid, untuk auto-train dari CSV.

---

### 4. `src/frontend/src/lib/api.ts`

**Perubahan**: API endpoint dari inference-service ke ml-engine

```typescript
// SEBELUM
const API_BASE_URL = "http://localhost:8001";  // inference-service

// SESUDAH  
const API_BASE_URL = "http://localhost:8004";  // ml-engine
```

**Alasan**: ML Engine sekarang jadi primary service untuk prediction, menggantikan inference-service yang deprecated.

---

## 🚀 Port Reference

| Service | Port | Deskripsi |
|---------|------|-----------|
| **Frontend (Vite)** | 5173 | React dashboard |
| **ML Engine** | 8004 | Primary API untuk prediction & training |
| **Ingestion Service** | 8002 | Coinbase WebSocket consumer |
| **Processing Service** | 8003 | Kafka consumer & OHLC aggregator |
| **Inference Service** | 8001 | ⚠️ DEPRECATED - gunakan ML Engine |
| **PostgreSQL** | 5434 | Database (user: kokops, pass: kokops_dev) |
| **Kafka** | 29092 | Message broker (external) |
| **Kafka UI** | 8080 | Kafka monitoring |
| **MLflow** | 5000 | ML experiment tracking |
| **n8n** | 5678 | Workflow automation |

---

## 🛠️ Setup Instructions

### Prerequisites
- Docker & Docker Compose
- Python 3.11+
- Node.js 18+
- PowerShell (Windows)

### Step 1: Start Infrastructure

```powershell
cd kokops
docker compose up -d
```

Ini akan start: Kafka, Zookeeper, PostgreSQL, Kafka UI, MLflow, n8n

### Step 2: Run Services (Separate Terminals)

#### Terminal 1 - Ingestion Service
```powershell
cd src/ingestion-service
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

$env:KAFKA_BOOTSTRAP_SERVERS="localhost:29092"
$env:KAFKA_TOPIC="btc-ticks"
$env:HOST="0.0.0.0"
$env:PORT="8002"
$env:SERVICE_NAME="ingestion-service"
$env:COINBASE_WS_URL="wss://ws-feed.exchange.coinbase.com"
$env:COINBASE_PRODUCT_IDS="BTC-USD"

uvicorn main:app --host 0.0.0.0 --port 8002 --reload
```

#### Terminal 2 - Processing Service
```powershell
cd src/processing-service
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

$env:KAFKA_BOOTSTRAP_SERVERS="localhost:29092"
$env:KAFKA_TOPIC="btc-ticks"
$env:KAFKA_CONSUMER_GROUP="processing-group"
$env:DATABASE_URL="postgresql://kokops:kokops_dev@localhost:5434/kokops"
$env:HOST="0.0.0.0"
$env:PORT="8003"
$env:SERVICE_NAME="processing-service"

uvicorn main:app --host 0.0.0.0 --port 8003 --reload
```

#### Terminal 3 - ML Engine (PRIMARY)
```powershell
cd src/ml-engine
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

$env:DATABASE_URL="postgresql://kokops:kokops_dev@localhost:5434/kokops"
$env:MLFLOW_TRACKING_URI="http://localhost:5000"
$env:HOST="0.0.0.0"
$env:PORT="8004"
$env:SERVICE_NAME="ml-engine"

uvicorn main:app --host 0.0.0.0 --port 8004 --reload
```

#### Terminal 4 - Frontend
```powershell
cd src/frontend
npm install
npm run dev
```

### Step 3: Setup n8n Auto-Retrain

1. Buka http://localhost:5678
2. Import workflow dari `n8n/ml-retrain-workflow.json`
3. **PENTING**: Aktifkan workflow (toggle ON di pojok kanan atas)
4. Save workflow

### Step 4: Verify Everything Works

```powershell
# Check ML Engine health
curl http://localhost:8004/health

# Check prediction
curl http://localhost:8004/predict?product_id=BTC-USD

# Manual retrain (for testing)
curl -X POST http://localhost:8004/retrain

# Check MLflow experiments
# Buka http://localhost:5000
```

---

## 🔍 Troubleshooting

### Error: "IndexError: index 2 is out of bounds"
**Penyebab**: Model hanya punya 2 class  
**Solusi**: Jalankan `/warmup` untuk retrain dari CSV
```powershell
curl -X POST http://localhost:8004/warmup
```

### Error: "Cannot compare tz-naive and tz-aware timestamps"
**Penyebab**: Timestamp dari CSV (tanpa timezone) vs database (dengan timezone)  
**Solusi**: Sudah di-fix di code dengan normalize timestamps

### n8n tidak auto-retrain
**Penyebab**: Workflow tidak aktif  
**Solusi**: 
1. Buka n8n → workflow "ML Engine Auto Retrain"
2. Toggle Active → ON (hijau)
3. Save

### Frontend error "Failed to fetch prediction"
**Penyebab**: ML Engine tidak running atau port salah  
**Solusi**: Pastikan ML Engine jalan di port 8004

---

## 📈 API Endpoints (ML Engine - port 8004)

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| GET | `/health` | Health check |
| GET | `/predict?product_id=BTC-USD` | Get prediction signal |
| GET | `/config` | Get model configuration |
| POST | `/retrain` | Retrain model (CSV + DB) |
| POST | `/warmup` | Train dari CSV only |
| GET | `/model/info` | Model information |
| GET | `/debug/db` | Debug database connection |

---

## 📝 Response Examples

### GET /predict
```json
{
  "product_id": "BTC-USD",
  "signal": "BUY",
  "confidence": 0.5008,
  "price": 88637.09,
  "sma_short": 0.0,
  "sma_long": 0.0,
  "model_version": "ml-engine-v1.0",
  "candle_count": 100,
  "timestamp": "2025-12-26T12:26:00+00:00",
  "method": "logistic_regression",
  "probabilities": {
    "SELL": 0.4393,
    "HOLD": 0.0599,
    "BUY": 0.5008
  }
}
```

### POST /retrain
```json
{
  "status": "success",
  "accuracy": 0.4920,
  "train_samples": 752,
  "test_samples": 189,
  "message": "Model trained with 962 samples (CSV: 802, DB: 160)",
  "features": ["sma_diff_pct", "roc_5", "roc_10", "volatility", "price_position", "volume_change", "rsi"]
}
```

---

## 👥 Team Notes

- **inference-service** (port 8001) sudah DEPRECATED, jangan dipakai
- Frontend sekarang connect ke **ml-engine** (port 8004)
- Setiap retrain menggabungkan CSV base data + live data dari Coinbase
- n8n harus AKTIF untuk auto-retrain setiap 2 menit
- Check MLflow (http://localhost:5000) untuk lihat experiment history
