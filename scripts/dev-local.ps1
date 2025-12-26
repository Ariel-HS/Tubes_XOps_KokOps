# Local development script for KokOps (Windows PowerShell)
# Runs infrastructure in Docker, services locally for debugging

param(
    [Parameter(Position=0)]
    [ValidateSet("ingestion", "processing", "inference", "ml-engine", "all")]
    [string]$Service = "all"
)

$ErrorActionPreference = "Stop"

# Get script directory
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
$IngestionDir = Join-Path $ProjectRoot "src\ingestion-service"
$ProcessingDir = Join-Path $ProjectRoot "src\processing-service"
$InferenceDir = Join-Path $ProjectRoot "src\inference-service"
$MLEngineDir = Join-Path $ProjectRoot "src\ml-engine"

Write-Host "=== KokOps Local Development Setup (PowerShell) ===" -ForegroundColor Cyan
Write-Host ""

# Function to setup Python virtual environment
function Setup-Venv {
    param(
        [string]$ServiceDir,
        [string]$ServiceName
    )
    
    Write-Host "[1/4] Setting up Python environment for $ServiceName..." -ForegroundColor Yellow
    
    $VenvPath = Join-Path $ServiceDir ".venv"
    if (-not (Test-Path $VenvPath)) {
        Write-Host "  Creating virtual environment for $ServiceName..."
        python -m venv $VenvPath
    }
    
    Write-Host "  Installing dependencies for $ServiceName..."
    $ActivateScript = Join-Path $VenvPath "Scripts\Activate.ps1"
    & $ActivateScript
    pip install -q -r (Join-Path $ServiceDir "requirements.txt")
    deactivate
}

# Setup virtual environments based on selection
switch ($Service) {
    "ingestion" { Setup-Venv -ServiceDir $IngestionDir -ServiceName "ingestion-service" }
    "processing" { Setup-Venv -ServiceDir $ProcessingDir -ServiceName "processing-service" }
    "inference" { Setup-Venv -ServiceDir $InferenceDir -ServiceName "inference-service" }
    "ml-engine" { Setup-Venv -ServiceDir $MLEngineDir -ServiceName "ml-engine" }
    "all" {
        Setup-Venv -ServiceDir $IngestionDir -ServiceName "ingestion-service"
        Setup-Venv -ServiceDir $ProcessingDir -ServiceName "processing-service"
        Setup-Venv -ServiceDir $InferenceDir -ServiceName "inference-service"
        Setup-Venv -ServiceDir $MLEngineDir -ServiceName "ml-engine"
    }
}

# Start infrastructure
Write-Host "[2/4] Starting infrastructure (Kafka, PostgreSQL, Kafka UI)..." -ForegroundColor Yellow
Set-Location $ProjectRoot
docker compose up -d zookeeper kafka postgres kafka-ui

Write-Host "    Waiting for services to be healthy..."

# Wait for Kafka (temporarily allow errors during health check loop)
Write-Host "    - Waiting for Kafka..."
$prevErrorAction = $ErrorActionPreference
$ErrorActionPreference = "SilentlyContinue"
do {
    $result = docker compose exec -T kafka kafka-broker-api-versions --bootstrap-server localhost:9092 2>$null
    if ($LASTEXITCODE -ne 0) { Start-Sleep -Seconds 2 }
} while ($LASTEXITCODE -ne 0)
$ErrorActionPreference = $prevErrorAction
Write-Host "    - Kafka is ready!" -ForegroundColor Green

# Wait for PostgreSQL
Write-Host "    - Waiting for PostgreSQL..."
$prevErrorAction = $ErrorActionPreference
$ErrorActionPreference = "SilentlyContinue"
do {
    $result = docker compose exec -T postgres pg_isready -U kokops 2>$null
    if ($LASTEXITCODE -ne 0) { Start-Sleep -Seconds 2 }
} while ($LASTEXITCODE -ne 0)
$ErrorActionPreference = $prevErrorAction
Write-Host "    - PostgreSQL is ready!" -ForegroundColor Green

Write-Host "[3/4] Infrastructure ready!" -ForegroundColor Green
Write-Host ""
Write-Host "=== Service URLs ===" -ForegroundColor Cyan
Write-Host "  Kafka UI:     http://localhost:8080"
Write-Host "  PostgreSQL:   localhost:5434 (user: kokops, password: kokops_dev)"
Write-Host ""

# Common environment variables
$env:KAFKA_BOOTSTRAP_SERVERS = "localhost:29092"
$env:KAFKA_TOPIC = "btc-ticks"

# Start services based on selection
switch ($Service) {
    "ingestion" {
        Write-Host "[4/4] Starting ingestion service..." -ForegroundColor Yellow
        Set-Location $IngestionDir
        & ".venv\Scripts\Activate.ps1"
        $env:HOST = "0.0.0.0"
        $env:PORT = "8002"
        $env:SERVICE_NAME = "ingestion-service-local"
        $env:COINBASE_WS_URL = "wss://ws-feed.exchange.coinbase.com"
        $env:COINBASE_PRODUCT_IDS = "BTC-USD"
        python -m uvicorn main:app --host 0.0.0.0 --port 8002 --reload
    }
    "processing" {
        Write-Host "[4/4] Starting processing service..." -ForegroundColor Yellow
        Set-Location $ProcessingDir
        & ".venv\Scripts\Activate.ps1"
        $env:HOST = "0.0.0.0"
        $env:PORT = "8003"
        $env:SERVICE_NAME = "processing-service-local"
        $env:KAFKA_CONSUMER_GROUP = "processing-group-local"
        $env:DATABASE_URL = "postgresql://kokops:kokops_dev@localhost:5434/kokops"
        $env:OHLC_INTERVAL_SECONDS = "60"
        $env:OHLC_FLUSH_INTERVAL_SECONDS = "10"
        python -m uvicorn main:app --host 0.0.0.0 --port 8003 --reload
    }
    "inference" {
        Write-Host "[4/4] Starting inference service..." -ForegroundColor Yellow
        Set-Location $InferenceDir
        & ".venv\Scripts\Activate.ps1"
        $env:HOST = "0.0.0.0"
        $env:PORT = "8001"
        $env:SERVICE_NAME = "inference-service-local"
        $env:DATABASE_URL = "postgresql://kokops:kokops_dev@localhost:5434/kokops"
        $env:SMA_SHORT_WINDOW = "5"
        $env:SMA_LONG_WINDOW = "20"
        $env:MIN_CANDLES_REQUIRED = "20"
        $env:DEFAULT_PRODUCT_ID = "BTC-USD"
        python -m uvicorn main:app --host 0.0.0.0 --port 8001 --reload
    }
    "ml-engine" {
        Write-Host "[4/4] Starting ML Engine service..." -ForegroundColor Yellow
        Set-Location $MLEngineDir
        & ".venv\Scripts\Activate.ps1"
        $env:HOST = "0.0.0.0"
        $env:PORT = "8004"
        $env:SERVICE_NAME = "ml-engine-local"
        $env:DATABASE_URL = "postgresql://kokops:kokops_dev@localhost:5434/kokops"
        $env:MLFLOW_TRACKING_URI = "http://localhost:5000"
        $env:MLFLOW_EXPERIMENT_NAME = "cryzen-crypto-prediction"
        $env:MODEL_NAME = "cryzen-signal-model"
        $env:SMA_SHORT_WINDOW = "5"
        $env:SMA_LONG_WINDOW = "20"
        $env:MIN_CANDLES_REQUIRED = "20"
        $env:DEFAULT_PRODUCT_ID = "BTC-USD"
        python -m uvicorn main:app --host 0.0.0.0 --port 8004 --reload
    }
    "all" {
        Write-Host "[4/4] Starting all services (run in separate PowerShell windows)" -ForegroundColor Yellow
        Write-Host ""
        Write-Host "Run these commands in separate PowerShell windows:" -ForegroundColor Cyan
        Write-Host ""
        Write-Host "  Terminal 1 (Ingestion):" -ForegroundColor White
        Write-Host "    cd $IngestionDir"
        Write-Host '    python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -q -r requirements.txt'
        Write-Host '    $env:KAFKA_BOOTSTRAP_SERVERS="localhost:29092"'
        Write-Host '    $env:KAFKA_TOPIC="btc-ticks"'
        Write-Host '    $env:HOST="0.0.0.0"; $env:PORT="8002"; $env:SERVICE_NAME="ingestion-service"'
        Write-Host '    $env:COINBASE_WS_URL="wss://ws-feed.exchange.coinbase.com"'
        Write-Host '    $env:COINBASE_PRODUCT_IDS="BTC-USD"'
        Write-Host "    uvicorn main:app --host 0.0.0.0 --port 8002 --reload"
        Write-Host ""
        Write-Host "  Terminal 2 (Processing):" -ForegroundColor White
        Write-Host "    cd $ProcessingDir"
        Write-Host '    python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -q -r requirements.txt'
        Write-Host '    $env:KAFKA_BOOTSTRAP_SERVERS="localhost:29092"; $env:KAFKA_TOPIC="btc-ticks"'
        Write-Host '    $env:KAFKA_CONSUMER_GROUP="processing-group"'
        Write-Host '    $env:DATABASE_URL="postgresql://kokops:kokops_dev@localhost:5434/kokops"'
        Write-Host '    $env:HOST="0.0.0.0"; $env:PORT="8003"; $env:SERVICE_NAME="processing-service"'
        Write-Host "    uvicorn main:app --host 0.0.0.0 --port 8003 --reload"
        Write-Host ""
        Write-Host "  Terminal 3 (ML Engine) [PRIMARY - for Frontend]:" -ForegroundColor Green
        Write-Host "    cd $MLEngineDir"
        Write-Host '    python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -q -r requirements.txt'
        Write-Host '    $env:DATABASE_URL="postgresql://kokops:kokops_dev@localhost:5434/kokops"'
        Write-Host '    $env:MLFLOW_TRACKING_URI="http://localhost:5000"'
        Write-Host '    $env:HOST="0.0.0.0"; $env:PORT="8004"; $env:SERVICE_NAME="ml-engine"'
        Write-Host "    uvicorn main:app --host 0.0.0.0 --port 8004 --reload"
        Write-Host ""
        Write-Host "  Terminal 4 (Inference - DEPRECATED, optional):" -ForegroundColor DarkGray
        Write-Host "    cd $InferenceDir"
        Write-Host '    python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -q -r requirements.txt'
        Write-Host '    $env:DATABASE_URL="postgresql://kokops:kokops_dev@localhost:5434/kokops"'
        Write-Host '    $env:HOST="0.0.0.0"; $env:PORT="8001"; $env:SERVICE_NAME="inference-service"'
        Write-Host "    uvicorn main:app --host 0.0.0.0 --port 8001 --reload"
        Write-Host ""
        Write-Host "  Terminal 5 (Frontend):" -ForegroundColor White
        Write-Host "    cd $ProjectRoot\src\frontend"
        Write-Host "    npm install"
        Write-Host "    npm run dev"
        Write-Host ""
        Write-Host "NOTE: Frontend sekarang connect ke ML Engine (port 8004), bukan inference-service" -ForegroundColor Yellow
        Write-Host ""
    }
}
