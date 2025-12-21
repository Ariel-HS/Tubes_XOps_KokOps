# KokOps

**Cryptocurrency Prediction Dashboard** — Real-time BTC-USD price analysis with ML-based Buy/Sell/Hold signals.

Built for IF4054 (Pengoperasian Sistem Perangkat Lunak) demonstrating end-to-end DevOps, DataOps, and MLOps integration on Kubernetes.

---

## System Architecture

```mermaid
flowchart TB
    subgraph "External"
        USER[User Browser]
        CB[Coinbase WebSocket API]
    end
    
    subgraph "Minikube Cluster"
        subgraph "Ingress Layer"
            ING[Nginx Ingress Controller]
        end
        
        subgraph "Application Layer"
            FE[Frontend<br/>React + Nginx]
            BE[Backend Service<br/>FastAPI]
            INF[Inference Service<br/>FastAPI + ML]
        end
        
        subgraph "Data Layer"
            KAFKA[Apache Kafka]
            PG[(PostgreSQL)]
        end
        
        subgraph "MLOps"
            MLF[MLflow]
        end
        
        subgraph "Orchestration"
            N8N[n8n]
            SS[Apache Superset]
        end
    end
    
    USER --> ING
    ING --> FE
    ING --> BE
    FE --> BE
    BE --> INF
    BE --> PG
    INF --> PG
    INF --> MLF
    CB --> KAFKA
    KAFKA --> PG
```

---

## Prerequisites

| Tool | Version | Purpose |
|------|---------|---------|
| Docker | 24.0+ | Container runtime |
| Minikube | 1.32+ | Local Kubernetes cluster |
| kubectl | 1.28+ | Kubernetes CLI |
| Node.js | 20 LTS | Frontend development |
| Python | 3.11+ | Backend development |

### Install Prerequisites

```bash
# Docker (Linux)
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Minikube
curl -LO https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64
sudo install minikube-linux-amd64 /usr/local/bin/minikube

# kubectl
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install kubectl /usr/local/bin/kubectl
```

---

## Quick Start

### 1. Start Minikube

```bash
minikube start

# Enable addons
minikube addons enable ingress
minikube addons enable metrics-server
minikube addons enable dashboard
```

### 2. Build and Deploy Locally

```bash
# Point Docker to Minikube's daemon (enables local builds)
eval $(minikube docker-env)

# Build backend
cd src/backend-service
docker build -t kokops/backend-service:local .

# Build frontend
cd ../frontend
docker build -t kokops/frontend:local .
cd ../..

# Apply Kubernetes manifests
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/backend/
kubectl apply -f k8s/frontend/
kubectl apply -f k8s/ingress.yaml
```

### 3. Access the Application

```bash
# Get Minikube IP
minikube ip

# Add to /etc/hosts (optional, for clean URLs)
echo "$(minikube ip) kokops.local" | sudo tee -a /etc/hosts

# Open in browser
minikube service frontend-service -n kokops --url
```

---

## Local Development (Without Kubernetes)

### Backend

```bash
cd src/backend-service

# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Copy environment file
cp .env.example .env
# Edit .env with your values

# Run development server
uvicorn main:app --reload --port 8000
```

### Frontend

```bash
cd src/frontend

# Install dependencies
npm install

# Copy environment file
cp .env.example .env

# Run development server
npm run dev
```

---

## CI/CD Pipeline

The project uses GitLab CI/CD with the following stages:

| Stage | Jobs | Description |
|-------|------|-------------|
| `build` | `build-backend`, `build-frontend` | Build Docker images |
| `test` | `test-backend`, `test-frontend` | Run tests and linting |
| `push` | `push-backend`, `push-frontend` | Push to GitLab Container Registry |
| `deploy` | `deploy-to-minikube` | Deploy to Kubernetes |

### Pipeline Triggers

- **Automatic**: On push to `main` branch
- **Manual**: Deploy stage requires manual trigger

### Setting Up CI/CD

1. **Configure GitLab Runner**:
   - Use shared runners from GitLab Informatika, or
   - Register your own runner with Docker executor

2. **Set CI/CD Variables** (Settings → CI/CD → Variables):

   | Variable | Description |
   |----------|-------------|
   | `KUBE_CONFIG` | Base64-encoded kubeconfig for Minikube |

3. **Generate KUBE_CONFIG**:

   ```bash
   # On your development machine
   cat ~/.kube/config | base64 -w0
   # Copy output to GitLab CI/CD variable
   ```

---

## Project Structure

```
kokops/
├── src/
│   ├── backend-service/       # FastAPI backend (API Gateway)
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   ├── main.py
│   │   └── app/
│   ├── inference-service/     # ML model serving
│   │   ├── requirements.txt
│   │   ├── main.py
│   │   └── app/
│   └── frontend/              # React dashboard
│       ├── Dockerfile
│       ├── nginx.conf
│       ├── package.json
│       └── src/
├── k8s/                       # Kubernetes manifests
│   ├── namespace.yaml
│   ├── ingress.yaml
│   ├── backend/
│   │   ├── configmap.yaml
│   │   ├── secret.yaml
│   │   ├── deployment.yaml
│   │   └── service.yaml
│   └── frontend/
│       ├── configmap.yaml
│       ├── deployment.yaml
│       └── service.yaml
├── docs/
│   ├── architecture.md
│   ├── step.md
│   └── information.md         # DevOps concepts explained
├── .gitlab-ci.yml
└── README.md
```

---

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Liveness probe |
| `/ready` | GET | Readiness probe |
| `/api/v1/predictions/current` | GET | Current prediction signal |
| `/api/v1/predictions/history` | GET | Historical signals |
| `/api/v1/market/summary` | GET | Market summary |
| `/api/v1/market/ohlc` | GET | OHLC candle data |

---

## Useful Commands

```bash
# View pod status
kubectl get pods -n kokops

# View logs
kubectl logs -f deployment/backend-service -n kokops

# Port forward for debugging
kubectl port-forward service/backend-service 8000:8000 -n kokops

# Open Kubernetes dashboard
minikube dashboard

# Delete everything
kubectl delete namespace kokops
```

---

## Team

**Group 5** - IF4054 Pengoperasian Sistem Perangkat Lunak

---

## References

- [Kubernetes Documentation](https://kubernetes.io/docs/)
- [Minikube Documentation](https://minikube.sigs.k8s.io/docs/)
- [GitLab CI/CD](https://docs.gitlab.com/ee/ci/)
- [Docker Documentation](https://docs.docker.com/)
