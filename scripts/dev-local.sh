#!/bin/bash
# Local development script for KokOps
# Runs infrastructure in Docker, services locally for debugging

set -e

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
INGESTION_DIR="$PROJECT_ROOT/src/ingestion-service"
PROCESSING_DIR="$PROJECT_ROOT/src/processing-service"
INFERENCE_DIR="$PROJECT_ROOT/src/inference-service"

echo "=== KokOps Local Development Setup ==="
echo ""

# Function to setup Python virtual environment
setup_venv() {
    local service_dir=$1
    local service_name=$2
    
    if [ ! -d "$service_dir/.venv" ]; then
        echo "  Creating virtual environment for $service_name..."
        python3 -m venv "$service_dir/.venv"
    fi
    
    echo "  Installing dependencies for $service_name..."
    source "$service_dir/.venv/bin/activate"
    pip install -q -r "$service_dir/requirements.txt"
    deactivate
}

# Parse command line arguments
SERVICE=""
while [[ $# -gt 0 ]]; do
    case $1 in
        ingestion|processing|inference|all)
            SERVICE=$1
            shift
            ;;
        *)
            echo "Usage: $0 [ingestion|processing|inference|all]"
            echo "  ingestion  - Run only ingestion service"
            echo "  processing - Run only processing service"
            echo "  inference  - Run only inference service"
            echo "  all        - Run all services (default)"
            exit 1
            ;;
    esac
done

SERVICE=${SERVICE:-all}

echo "[1/4] Setting up Python environments..."
if [ "$SERVICE" = "ingestion" ] || [ "$SERVICE" = "all" ]; then
    setup_venv "$INGESTION_DIR" "ingestion-service"
fi
if [ "$SERVICE" = "processing" ] || [ "$SERVICE" = "all" ]; then
    setup_venv "$PROCESSING_DIR" "processing-service"
fi

echo "[2/4] Starting infrastructure (Kafka, PostgreSQL, Kafka UI)..."
docker compose up -d zookeeper kafka postgres kafka-ui

echo "    Waiting for services to be healthy..."
echo "    - Waiting for Kafka..."
until docker compose exec -T kafka kafka-broker-api-versions --bootstrap-server localhost:9092 >/dev/null 2>&1; do
    sleep 2
done
echo "    - Kafka is ready!"

echo "    - Waiting for PostgreSQL..."
until docker compose exec -T postgres pg_isready -U kokops >/dev/null 2>&1; do
    sleep 2
done
echo "    - PostgreSQL is ready!"

echo "[3/4] Infrastructure ready!"
echo ""
echo "=== Service URLs ==="
echo "  Kafka UI:     http://localhost:8080"
echo "  PostgreSQL:   localhost:5433 (user: kokops, password: kokops_dev)"
echo ""

# Common environment variables
export KAFKA_BOOTSTRAP_SERVERS="localhost:29092"
export KAFKA_TOPIC="btc-ticks"

# Start services based on selection
case $SERVICE in
    ingestion)
        echo "[4/4] Starting ingestion service..."
        cd "$INGESTION_DIR"
        source .venv/bin/activate
        export HOST="0.0.0.0"
        export PORT="8002"
        export SERVICE_NAME="ingestion-service-local"
        export COINBASE_WS_URL="wss://ws-feed.exchange.coinbase.com"
        export COINBASE_PRODUCT_IDS="BTC-USD"
        python -m uvicorn main:app --host 0.0.0.0 --port 8002 --reload
        ;;
    
    processing)
        echo "[4/4] Starting processing service..."
        cd "$PROCESSING_DIR"
        source .venv/bin/activate
        export HOST="0.0.0.0"
        export PORT="8003"
        export SERVICE_NAME="processing-service-local"
        export KAFKA_CONSUMER_GROUP="processing-group-local"
        export DATABASE_URL="postgresql://kokops:kokops_dev@localhost:5433/kokops"
        export OHLC_INTERVAL_SECONDS="60"
        export OHLC_FLUSH_INTERVAL_SECONDS="10"
        python -m uvicorn main:app --host 0.0.0.0 --port 8003 --reload
        ;;
    
    inference)
        echo "[4/4] Starting inference service..."
        cd "$INFERENCE_DIR"
        source .venv/bin/activate
        export HOST="0.0.0.0"
        export PORT="8001"
        export SERVICE_NAME="inference-service-local"
        export DATABASE_URL="postgresql://kokops:kokops_dev@localhost:5433/kokops"
        export SMA_SHORT_WINDOW="5"
        export SMA_LONG_WINDOW="20"
        export MIN_CANDLES_REQUIRED="20"
        export DEFAULT_PRODUCT_ID="BTC-USD"
        python -m uvicorn main:app --host 0.0.0.0 --port 8001 --reload
        ;;
    
    all)
        echo "[4/4] Starting all services (run in separate terminals)"
        echo ""
        echo "Run these commands in separate terminals:"
        echo ""
        echo "  Terminal 1 (Ingestion):"
        echo "    cd $INGESTION_DIR && python3 -m venv .venv && source .venv/bin/activate && pip install -q -r requirements.txt && source .venv/bin/activate"
        echo "    export KAFKA_BOOTSTRAP_SERVERS=localhost:29092 KAFKA_TOPIC=btc-ticks"
        echo "    export HOST=0.0.0.0 PORT=8002 SERVICE_NAME=ingestion-service"
        echo "    export COINBASE_WS_URL=wss://ws-feed.exchange.coinbase.com COINBASE_PRODUCT_IDS=BTC-USD"
        echo "    uvicorn main:app --host 0.0.0.0 --port 8002 --reload"
        echo ""
        echo "  Terminal 2 (Processing):"
        echo "    cd $PROCESSING_DIR && python3 -m venv .venv && source .venv/bin/activate && pip install -q -r requirements.txt && source .venv/bin/activate"
        echo "    export KAFKA_BOOTSTRAP_SERVERS=localhost:29092 KAFKA_TOPIC=btc-ticks KAFKA_CONSUMER_GROUP=processing-group"
        echo "    export DATABASE_URL=postgresql://kokops:kokops_dev@localhost:5433/kokops"
        echo "    export HOST=0.0.0.0 PORT=8003 SERVICE_NAME=processing-service"
        echo "    uvicorn main:app --host 0.0.0.0 --port 8003 --reload"
        echo ""
        echo "  Terminal 3 (Inference):"
        echo "    cd $INFERENCE_DIR && python3 -m venv .venv && source .venv/bin/activate && pip install -q -r requirements.txt && source .venv/bin/activate"
        echo "    export DATABASE_URL=postgresql://kokops:kokops_dev@localhost:5433/kokops"
        echo "    export HOST=0.0.0.0 PORT=8001 SERVICE_NAME=inference-service"
        echo "    uvicorn main:app --host 0.0.0.0 --port 8001 --reload"
        echo ""
        ;;
esac

