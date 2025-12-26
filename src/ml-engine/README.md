# 🤖 Cryzen MLOps Documentation

## Machine Learning Services untuk Crypto Signal Prediction

**ml-engine** adalah service utama untuk ML prediction yang terintegrasi dengan MLflow. Service ini sekarang menjadi **primary backend** untuk frontend dashboard.

> ⚠️ **UPDATE**: `inference-service` sudah deprecated. Frontend sekarang connect ke `ml-engine` (port 8004).

---

## 📊 Arsitektur Sistem (Updated)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        CRYZEN SYSTEM ARCHITECTURE                            │
└─────────────────────────────────────────────────────────────────────────────┘

    ┌─────────────┐         ┌─────────────┐         ┌─────────────┐
    │  Coinbase   │────────→│  Ingestion  │────────→│    Kafka    │
    │  WebSocket  │         │   Service   │         │             │
    └─────────────┘         │  (8002)     │         └──────┬──────┘
                            └─────────────┘                │
                                                           ▼
                                                    ┌─────────────┐
                                                    │ Processing  │
                                                    │   Service   │
                                                    │   (8003)    │
                                                    └──────┬──────┘
                                                           │
                                                           ▼
    ┌─────────────┐         ┌─────────────┐         ┌─────────────┐
    │   MLflow    │◄────────│  ml-engine  │◄────────│ PostgreSQL  │
    │   (5000)    │         │   (8004)    │         │   (5434)    │
    │             │         │ ★ PRIMARY   │         │             │
    └─────────────┘         └──────┬──────┘         └─────────────┘
                                   │
                                   │ API: /predict, /retrain
                                   ▼
                            ┌─────────────┐
                            │  Frontend   │
                            │   (3000)    │
                            └─────────────┘
```

---

## 🔄 Status: ml-engine vs inference-service

| Aspek | **ml-engine** ⭐ | **inference-service** |
|-------|------------------|----------------------|
| **Status** | ✅ **ACTIVE (Primary)** | ⚠️ DEPRECATED |
| **Frontend** | ✅ Connected | ❌ Disconnected |
| **Port** | 8004 | 8001 (legacy) |
| **Model** | Logistic Regression + SMA | SMA only |
| **MLflow** | ✅ Full integration | ❌ None |
| **Training** | ✅ `/retrain`, `/warmup` | ❌ None |
| **Docker** | Default profile | `--profile legacy` |

### Kenapa ml-engine Jadi Primary?

1. **Full MLOps Support**: Training, retraining, model registry
2. **Compatible API**: Endpoint `/predict`, `/health`, `/config` sama dengan inference-service
3. **Future-proof**: Bisa upgrade model tanpa ubah frontend

---

## 🌊 Flow Aliran Data

### 1. Data Ingestion Flow
```
Coinbase API → ingestion-service → Kafka → processing-service → PostgreSQL
     │                                                              │
     │              (Real-time BTC-USD ticks)                       │
     │                                                              │
     └──────────────────────────────────────────────────────────────┘
                              OHLC Candles stored
```

### 2. Prediction Flow (Production)
```
Frontend ──GET /predict──→ inference-service ──query──→ PostgreSQL
    │                            │                          │
    │                            │         ┌────────────────┘
    │                            ▼         ▼
    │                     Calculate SMA Crossover
    │                            │
    │                            ▼
    └──────────── { signal: "BUY/SELL/HOLD" } ────────────
```

### 3. Training Flow (MLOps)
```
                    ┌─────────────────────────────────┐
                    │         ml-engine               │
                    │                                 │
Kaggle CSV ───────→ │  /warmup (initial training)    │
                    │         │                       │
                    │         ▼                       │
PostgreSQL ───────→ │  /retrain (periodic retrain)   │──→ MLflow
                    │         │                       │    (Tracking)
                    │         ▼                       │
                    │  LogisticRegression Model       │──→ MLflow
                    │         │                       │    (Registry)
                    │         ▼                       │
                    │  /predict (ML-based)           │
                    └─────────────────────────────────┘
```

### 4. Complete System Flow
```
┌────────────────────────────────────────────────────────────────────────────┐
│                                                                            │
│    ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌──────────────┐       │
│    │Coinbase │────→│Ingestion│────→│  Kafka  │────→│ Processing   │       │
│    │   API   │     │ Service │     │         │     │   Service    │       │
│    └─────────┘     └─────────┘     └─────────┘     └──────┬───────┘       │
│                                                           │               │
│                                                           ▼               │
│                                                    ┌──────────────┐       │
│                                                    │  PostgreSQL  │       │
│                                                    │  (OHLC Data) │       │
│                                                    └───────┬──────┘       │
│                                                            │              │
│                          ┌─────────────────────────────────┼──────┐       │
│                          │                                 │      │       │
│                          ▼                                 ▼      │       │
│                   ┌──────────────┐                  ┌────────────┐│       │
│                   │  Inference   │                  │ ML Engine  ││       │
│                   │   Service    │                  │            │├──→MLflow
│                   │  (Port 8001) │                  │(Port 8004) ││       │
│                   └──────┬───────┘                  └─────┬──────┘│       │
│                          │                                │       │       │
│                          └────────────────┬───────────────┘       │       │
│                                           │                       │       │
│                                           ▼                       │       │
│                                    ┌──────────────┐               │       │
│                                    │   Frontend   │               │       │
│                                    │  Dashboard   │               │       │
│                                    │ (Port 3000)  │               │       │
│                                    └──────────────┘               │       │
│                                                                   │       │
└───────────────────────────────────────────────────────────────────────────┘
```

---

## 🚀 Cara Menjalankan Sistem

### Prerequisites
- Docker & Docker Compose
- Python 3.11+
- (Optional) Minikube untuk Kubernetes deployment

### Option 1: Docker Compose (Recommended)

```bash
# Start semua services
docker compose up -d

# Atau start ML services saja
docker compose up -d postgres mlflow ml-engine
```

**Service URLs:**
| Service | URL |
|---------|-----|
| ML Engine API | http://localhost:8004 |
| ML Engine Docs | http://localhost:8004/docs |
| MLflow UI | http://localhost:5000 |
| Inference Service | http://localhost:8001 |
| Frontend | http://localhost:3000 |
| Kafka UI | http://localhost:8080 |
| PostgreSQL | localhost:5434 |

### Option 2: Local Development

```powershell
# 1. Start infrastructure
docker compose up -d postgres kafka zookeeper

# 2. Setup ml-engine
cd src/ml-engine
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. Set environment variables
$env:DATABASE_URL = "postgresql://kokops:kokops_dev@localhost:5434/kokops"
$env:MLFLOW_TRACKING_URI = "http://localhost:5000"

# 4. Run warmup training (initial model)
python scripts/warmup_training.py --csv data/COIN_stock_data.csv

# 5. Start service
uvicorn main:app --host 0.0.0.0 --port 8004 --reload
```

### Option 3: Using dev-local.ps1 Script

```powershell
# Run ML Engine only
.\scripts\dev-local.ps1 ml-engine

# Run all services
.\scripts\dev-local.ps1 all
```

---

## 📡 API Endpoints

### ML Engine (Port 8004)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check dengan status DB & model |
| `/ready` | GET | Readiness probe untuk K8s |
| `/predict` | POST | Prediction dengan pilihan method (sma/ml) |
| `/predict/latest` | GET | Quick prediction dengan default settings |
| `/retrain` | POST | Retrain model dari data PostgreSQL |
| `/warmup` | POST | Initial training dari CSV file |
| `/model/info` | GET | Info model yang sedang loaded |
| `/model/load` | POST | Load model dari local/MLflow |

### Inference Service (Port 8001)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/ready` | GET | Readiness probe |
| `/api/v1/predictions/current` | GET | Current prediction (SMA) |
| `/api/v1/predictions/history` | GET | Historical predictions |

---

## 🧪 Testing API

### 1. Health Check
```bash
curl http://localhost:8004/health
```

### 2. Get Prediction (SMA Method)
```bash
curl -X POST http://localhost:8004/predict \
  -H "Content-Type: application/json" \
  -d '{"method": "sma", "candles": 100}'
```

### 3. Get Prediction (ML Method)
```bash
curl -X POST http://localhost:8004/predict \
  -H "Content-Type: application/json" \
  -d '{"method": "ml", "candles": 100}'
```

### 4. Warmup Training (Initial Model)
```bash
curl -X POST http://localhost:8004/warmup
```

### 5. Retrain dari Database
```bash
curl -X POST http://localhost:8004/retrain \
  -H "Content-Type: application/json" \
  -d '{"log_to_mlflow": true}'
```

### 6. Model Info
```bash
curl http://localhost:8004/model/info
```

---

## 🔧 Model Details

### Features yang Digunakan

| Feature | Description |
|---------|-------------|
| `sma_diff_pct` | Selisih SMA short vs long (%) |
| `roc_5` | Rate of Change 5 periode |
| `roc_10` | Rate of Change 10 periode |
| `volatility` | Rolling standard deviation |
| `price_position` | Posisi harga dalam range H-L |
| `volume_change` | Perubahan volume (%) |
| `rsi` | RSI-like momentum indicator |

### Signal Labels

| Label | Nilai | Kondisi |
|-------|-------|---------|
| BUY | 2 | Future return > +0.5% |
| HOLD | 1 | -0.5% ≤ Future return ≤ +0.5% |
| SELL | 0 | Future return < -0.5% |

### Model Parameters (Default)

```yaml
SMA_SHORT_WINDOW: 5
SMA_LONG_WINDOW: 20
MIN_CANDLES_REQUIRED: 20
TRAIN_TEST_SPLIT: 0.2
```

---

## 📦 MLflow Integration

### Tracking URI
```
http://mlflow:5000  (Docker)
http://localhost:5000  (Local)
```

### Experiment Name
```
cryzen-crypto-prediction
```

### Registered Model Name
```
cryzen-signal-model
```

### What Gets Logged
- **Parameters**: SMA windows, model type, features
- **Metrics**: Accuracy, train/test samples
- **Artifacts**: Trained model, scaler
- **Model Registry**: Versioned model untuk deployment

---

## 🏗️ Kubernetes Deployment

```bash
# Apply all manifests
kubectl apply -k src/k8s/

# Check deployments
kubectl get pods
kubectl get svc

# Port forward ML Engine
kubectl port-forward svc/ml-engine-service 8004:8004

# Port forward MLflow
kubectl port-forward svc/mlflow-service 5000:5000
```

---

## 📁 File Structure

```
src/ml-engine/
├── main.py                 # FastAPI application
├── requirements.txt        # Python dependencies
├── Dockerfile             # Container definition
├── .env.example           # Environment template
├── app/
│   ├── __init__.py
│   ├── config.py          # Pydantic settings
│   ├── db_client.py       # PostgreSQL queries
│   └── model_manager.py   # MLflow & sklearn logic
├── scripts/
│   └── warmup_training.py # Initial training script
└── data/
    └── COIN_stock_data.csv # Kaggle warmup data

src/inference-service/
├── main.py                # FastAPI (lightweight)
├── requirements.txt       # Minimal dependencies
├── Dockerfile
└── app/
    ├── config.py
    ├── routers/
    │   ├── health.py
    │   └── predictions.py
    └── services/
        ├── db_reader.py
        └── sma_predictor.py  # Hardcoded SMA logic
```

---

## ⚠️ Known Limitations

1. **Coinbase API**: Butuh VPN karena diblokir di Indonesia
2. **Model Accuracy**: Fokus pada pipeline, bukan akurasi model
3. **MLflow**: Perlu setup database terpisah untuk production

---

## 🔗 Related Services

| Service | Port | Repository Path |
|---------|------|-----------------|
| Frontend | 3000 | `src/frontend/` |
| Inference Service | 8001 | `src/inference-service/` |
| ML Engine | 8004 | `src/ml-engine/` |
| Ingestion Service | 8002 | `src/ingestion-service/` |
| Processing Service | 8003 | `src/processing-service/` |
| MLflow | 5000 | (Docker image) |
| PostgreSQL | 5434 | `docker/postgres/` |
| Kafka | 29092 | (Docker image) |

---

## 👨‍💻 Author

**MLOps Role** - IF4054 Pengoperasian Sistem Perangkat Lunak  
Institut Teknologi Bandung
