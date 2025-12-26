# KokOps System Architecture

## Overview

Real-time cryptocurrency prediction dashboard with ML-based Buy/Sell/Hold signals.
Built with DevOps, DataOps, and MLOps integration on Kubernetes (Minikube).

---

## Architecture Diagram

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
            INF[Inference Service<br/>FastAPI + ML Model]
            MLF[MLflow<br/>Model Registry]
            N8N[n8n<br/>Workflow Automation]
        end
    end
    
    COINBASE --> INGEST
    INGEST --> KAFKA
    KAFKA --> PROC
    PROC --> PG
    
    USER -->|"NodePort"| FE
    FE -->|"Internal API Call"| INF
    FE -->|"Embed iframe"| SS
    
    INF --> PG
    INF --> MLF
    SS --> PG
    N8N --> INF
    N8N --> MLF
```

---

## Service Roles

| Service | Role | Technology |
|---------|------|------------|
| **Ingestion** | Coinbase WebSocket → Kafka producer | Python, confluent-kafka |
| **Processing** | Kafka consumer → OHLC aggregation → PostgreSQL | Python, confluent-kafka, SQLAlchemy |
| **Inference** | ML predictions, model serving, retraining endpoint | FastAPI, scikit-learn, MLflow |
| **Frontend** | Dashboard with embedded Superset iframe | React, TypeScript, TailwindCSS |
| **Superset** | OHLC visualization (embedded in Frontend) | Apache Superset |
| **n8n** | Retraining workflow orchestration | n8n |

---

## Service Exposure (Minikube)

Services are exposed via **NodePort** instead of Ingress. This allows direct browser access through Minikube's IP.

| Service | Type | Port | Access Method |
|---------|------|------|---------------|
| **Frontend** | NodePort | 30080 | `minikube service frontend` |
| **Inference Service** | ClusterIP | 8000 | Internal: `http://inference-service:8000` |
| **Superset** | NodePort | 30088 | `minikube service superset` |
| **PostgreSQL** | ClusterIP | 5432 | Internal only |
| **Kafka** | ClusterIP | 9092 | Internal only |
| **MLflow** | NodePort | 30500 | `minikube service mlflow` |
| **n8n** | NodePort | 30678 | `minikube service n8n` |

**Key Points:**

- **Frontend** is exposed externally via NodePort for user access
- **Inference Service** uses ClusterIP; Frontend calls it using Kubernetes internal DNS (`http://inference-service:8000/api/predict`)
- **Superset** is exposed via NodePort so the Frontend can embed it in an iframe using the external URL

---

## Frontend-Superset Integration

The Frontend embeds Apache Superset dashboards using an iframe. This requires:

1. **Superset CORS Configuration**: Allow the Frontend origin
2. **Superset Embedding**: Enable `FEATURE_FLAGS["EMBEDDABLE_CHARTS"]` and `PUBLIC_ROLE_LIKE = "Gamma"`
3. **Guest Token Authentication**: Superset generates guest tokens for anonymous dashboard access

```mermaid
sequenceDiagram
    participant User
    participant Frontend
    participant Superset
    
    User->>Frontend: Access Dashboard
    Frontend->>Superset: Request Guest Token (if auth required)
    Superset-->>Frontend: Guest Token
    Frontend->>Frontend: Render iframe with Superset URL
    Superset-->>User: Dashboard Visualization
```

---

## Data Flow

```markdown
1. Coinbase WebSocket → Ingestion Service (WebSocket connection)
2. Ingestion → Kafka topic "btc-ticks" (raw tick data)
3. Processing consumes from Kafka
4. Processing → OHLC candles → PostgreSQL (1-minute aggregation)
5. User accesses Frontend via NodePort
6. Frontend calls Inference Service → ML prediction (Buy/Sell/Hold)
7. Frontend embeds Superset iframe → OHLC visualization
8. Superset reads PostgreSQL → Renders charts
```

---

## Database Schema

```mermaid
erDiagram
    raw_ticks {
        SERIAL id PK
        VARCHAR product_id
        DECIMAL price
        DECIMAL volume_24h
        DECIMAL best_bid
        DECIMAL best_ask
        VARCHAR side
        TIMESTAMPTZ timestamp
        BIGINT sequence
        TIMESTAMPTZ created_at
    }

    ohlc_candles {
        SERIAL id PK
        VARCHAR product_id
        TIMESTAMPTZ timestamp
        VARCHAR interval
        DECIMAL open
        DECIMAL high
        DECIMAL low
        DECIMAL close
        DECIMAL volume
        TIMESTAMPTZ created_at
    }

    predictions {
        SERIAL id PK
        VARCHAR product_id
        TIMESTAMPTZ timestamp
        VARCHAR signal
        DECIMAL confidence
        DECIMAL price
        DECIMAL sma_short
        DECIMAL sma_long
        VARCHAR model_version
        TIMESTAMPTZ created_at
    }

    raw_ticks ||--o{ ohlc_candles : "aggregates into"
    ohlc_candles ||--o{ predictions : "generates"
```

| Table | Purpose | Indexed By |
|-------|---------|------------|
| `raw_ticks` | Raw ticker data from Coinbase WebSocket | `(product_id, timestamp DESC)` |
| `ohlc_candles` | 1-minute OHLC aggregated candles | `(product_id, timestamp DESC)` |
| `predictions` | ML model Buy/Sell/Hold signals | `(product_id, timestamp DESC)` |
