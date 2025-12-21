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
        subgraph "Ingress Layer"
            ING[Nginx Ingress Controller]
        end
        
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
            INF[Inference Service<br/>FastAPI + ML Model]
            SS[Apache Superset<br/>Visualization]
        end
        
        subgraph "MLOps"
            MLF[MLflow<br/>Model Registry]
            N8N[n8n<br/>Workflow Automation]
        end
    end
    
    COINBASE --> INGEST
    INGEST --> KAFKA
    KAFKA --> PROC
    PROC --> PG
    
    USER --> ING
    ING -->|"/"| FE
    ING -->|"/api/*"| INF
    ING -->|"/superset/*"| SS
    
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
| **Inference** | ML predictions, model serving | FastAPI, scikit-learn, MLflow |
| **Frontend** | Dashboard with embedded Superset | React, TypeScript, TailwindCSS |
| **Superset** | OHLC visualization | Apache Superset |
| **n8n** | Retraining workflow orchestration | n8n |

---

## Ingress Routing

| Path | Target Service | Purpose |
|------|----------------|---------|
| `/` | Frontend | React dashboard |
| `/api/*` | Inference Service | Prediction API |
| `/superset/*` | Superset | Embedded visualizations |

---

## Data Flow

```markdown
1. Coinbase WebSocket → Ingestion Service
2. Ingestion → Kafka topic "btc-ticks"
3. Processing consumes from Kafka
4. Processing → OHLC candles → PostgreSQL
5. Superset reads PostgreSQL → Visualizes OHLC
6. Inference reads PostgreSQL → ML prediction
7. Frontend embeds Superset + calls /api/predict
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
