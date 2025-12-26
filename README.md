# KokOps

**Cryptocurrency Prediction Dashboard** — Real-time BTC-USD prediction with ML-based Buy/Sell/Hold signals.

---

## System Architecture

Detailed architecture documentation: [docs/architecture.md](docs/architecture.md)

```mermaid
flowchart TB
    subgraph "External"
        COINBASE[Coinbase WebSocket API]
        USER[User Browser]
    end
    
    subgraph "Minikube Cluster"
        subgraph "Data Pipeline"
            INGEST[Ingestion Service<br/>WebSocket → Kafka]
            KAFKA[Apache Kafka<br/>Message Queue]
            PROC[Processing Service<br/>Kafka → PostgreSQL]
        end
        
        subgraph "Storage"
            PG[(PostgreSQL<br/>OHLC Data)]
        end
        
        subgraph "Application Layer"
            FE[Frontend<br/>React + Embedded Superset]
            SS[Apache Superset<br/>Visualization]
        end
        
        subgraph "MLOps"
            MLE[ML Engine<br/>FastAPI + ML Model]
            MLF[MLflow<br/>Model Registry]
            N8N[n8n<br/>Workflow Automation]
        end
    end
    
    COINBASE --> INGEST
    INGEST --> KAFKA
    KAFKA --> PROC
    PROC --> PG
    
    USER -->|"NodePort"| FE
    FE -->|"Internal API Call"| MLE
    FE -->|"Embed iframe"| SS
    
    MLE --> PG
    MLE --> MLF
    SS --> PG
    N8N --> MLE
    N8N --> MLF
```

---

## Prerequisites

| Tool | Version | Purpose |
|------|---------|---------|
| Docker | 24.0+ | Container runtime |
| Minikube | 1.32+ | Local Kubernetes cluster |
| kubectl | 1.28+ | Kubernetes CLI |
| Node.js | 20 LTS | Frontend development (Local) |
| Python | 3.11+ | Backend development (Local) |

---

## Running with Minikube

This is the recommended way to run the full system.

### 1. Start Minikube

Start Minikube with necessary addons enabled.

```bash
minikube start --addons=ingress,metrics-server,dashboard
```

### 2. Build Images Locally

Since we are developing locally, we build images directly into Minikube's Docker daemon. This avoids the need to push to a remote registry.

```bash
# Point your shell to Minikube's Docker daemon
eval $(minikube docker-env)

# Build services
docker build -t frontend:local ./src/frontend
docker build -t ingestion-service:local ./src/ingestion-service
docker build -t processing-service:local ./src/processing-service
docker build -t ml-engine:local ./src/inference-service
```

### 3. Deploy to Kubernetes

Apply the Kubernetes manifests.

```bash
# Apply all manifests
kubectl apply -k src/k8s/
```

### 4. Use Local Images

The default manifests are set up for CI/CD with GitLab Registry. Override them to use the local images you just built.

```bash
# Update deployments to use local images
kubectl set image deployment/frontend frontend=frontend:local
kubectl set image deployment/ingestion-service ingestion-service=ingestion-service:local
kubectl set image deployment/processing-service processing-service=processing-service:local
kubectl set image deployment/ml-engine ml-engine=ml-engine:local
```

### 5. Access the Application

```bash
# Open Frontend in Browser
minikube service frontend
```

**Other Services:**

- N8N: `minikube service n8n`
- MLflow: `minikube service mlflow`
- Superset: `minikube service superset`

---

## Running Locally (Manual)

If you prefer running services directly on your machine (without Kubernetes), follow these steps.

### 1. Start Infrastructure

Run the base infrastructure (Kafka, PostgreSQL) using Docker Compose.

```bash
docker compose up -d zookeeper kafka postgres kafka-ui
```

*Wait for services to be ready.*

- Kafka UI: <http://localhost:8080>
- PostgreSQL: localhost:5433

### 2. Run Ingestion Service

Open a new terminal.

```bash
cd src/ingestion-service

# Setup Env
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Configure & Run
export KAFKA_BOOTSTRAP_SERVERS=localhost:29092
export KAFKA_TOPIC=btc-ticks
export HOST=0.0.0.0 PORT=8002 SERVICE_NAME=ingestion-service
export COINBASE_WS_URL=wss://ws-feed.exchange.coinbase.com
export COINBASE_PRODUCT_IDS=BTC-USD

uvicorn main:app --host 0.0.0.0 --port 8002 --reload
```

### 3. Run Processing Service

Open a new terminal.

```bash
cd src/processing-service

# Setup Env
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Configure & Run
export KAFKA_BOOTSTRAP_SERVERS=localhost:29092
export KAFKA_TOPIC=btc-ticks
export KAFKA_CONSUMER_GROUP=processing-group-local
export DATABASE_URL=postgresql://kokops:kokops_dev@localhost:5433/kokops
export HOST=0.0.0.0 PORT=8003 SERVICE_NAME=processing-service

uvicorn main:app --host 0.0.0.0 --port 8003 --reload
```

### 4. Run ML Engine (Inference)

Open a new terminal.

```bash
cd src/inference-service

# Setup Env
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Configure & Run
export DATABASE_URL=postgresql://kokops:kokops_dev@localhost:5433/kokops
export HOST=0.0.0.0 PORT=8001 SERVICE_NAME=inference-service

uvicorn main:app --host 0.0.0.0 --port 8001 --reload
```

### 5. Run Frontend

Open a new terminal.

```bash
cd src/frontend

# Setup
npm install

# Run
npm run dev
```

Access at <http://localhost:5173>.

---

## Project Structure

```
kokops/
├── src/
│   ├── ingestion-service/     # WebSocket → Kafka
│   ├── processing-service/    # Kafka → Postgres (OHLC Aggregation)
│   ├── inference-service/     # FastAPI ML Model (ml-engine)
│   └── frontend/              # React Dashboard
├── k8s/                       # Kubernetes Manifests
│   ├── kafka/
│   ├── postgres/
│   ├── superset/
│   ├── ml-engine/
│   └── ...
├── docs/                      # Documentation
├── scripts/                   # Helper scripts
└── README.md
```

## Team

**Group 5** - IF4054 Pengoperasian Sistem Perangkat Lunak


