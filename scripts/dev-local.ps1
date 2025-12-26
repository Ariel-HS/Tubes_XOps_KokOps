# Local development script for KokOps (Windows PowerShell)
# Runs infrastructure in Docker, services locally for debugging

param(
    [Parameter(Position=0)]
    [ValidateSet("ingestion", "processing", "inference", "ml-engine", "all")]
    [string]$Service = "all"
)

$ErrorActionPreference = "Stop"

# Fix SSL Certificate issue (PostgreSQL sets invalid SSL_CERT_FILE)
# This prevents pip from installing packages
if ($env:SSL_CERT_FILE -and -not (Test-Path $env:SSL_CERT_FILE)) {
    Write-Host "[FIX] Clearing invalid SSL_CERT_FILE: $env:SSL_CERT_FILE" -ForegroundColor Yellow
    $env:SSL_CERT_FILE = $null
    $env:REQUESTS_CA_BUNDLE = $null
}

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
    
    # Try normal pip install first, fallback to trusted hosts if SSL fails
    $RequirementsFile = Join-Path $ServiceDir "requirements.txt"
    try {
        pip install -q -r $RequirementsFile 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "pip failed" }
    } catch {
        Write-Host "  [WARN] pip failed, retrying with trusted hosts..." -ForegroundColor Yellow
        pip install -q --trusted-host pypi.org --trusted-host pypi.python.org --trusted-host files.pythonhosted.org -r $RequirementsFile
    }
    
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
        Write-Host "=== FIX SSL (run once if pip fails) ===" -ForegroundColor Red
        Write-Host '  $env:SSL_CERT_FILE = $null'
        Write-Host '  pip config set global.trusted-host "pypi.org pypi.python.org files.pythonhosted.org"'
        Write-Host ""
        Write-Host "========================================" -ForegroundColor Cyan
        Write-Host "  TERMINAL 1 - INGESTION (port 8002)" -ForegroundColor Cyan  
        Write-Host "========================================" -ForegroundColor Cyan
        Write-Host "cd $IngestionDir"
        Write-Host 'if (-not (Test-Path .venv)) { python -m venv .venv }'
        Write-Host '.\.venv\Scripts\Activate.ps1; pip install -q -r requirements.txt'
        Write-Host '$env:KAFKA_BOOTSTRAP_SERVERS="localhost:29092"; $env:KAFKA_TOPIC="btc-ticks"'
        Write-Host '$env:COINBASE_WS_URL="wss://ws-feed.exchange.coinbase.com"; $env:COINBASE_PRODUCT_IDS="BTC-USD"'
        Write-Host 'python -m uvicorn main:app --host 0.0.0.0 --port 8002 --reload'
        Write-Host ""
        Write-Host "========================================" -ForegroundColor Cyan
        Write-Host "  TERMINAL 2 - PROCESSING (port 8003)" -ForegroundColor Cyan
        Write-Host "========================================" -ForegroundColor Cyan
        Write-Host "cd $ProcessingDir"
        Write-Host 'if (-not (Test-Path .venv)) { python -m venv .venv }'
        Write-Host '.\.venv\Scripts\Activate.ps1; pip install -q -r requirements.txt'
        Write-Host '$env:KAFKA_BOOTSTRAP_SERVERS="localhost:29092"; $env:KAFKA_TOPIC="btc-ticks"'
        Write-Host '$env:KAFKA_CONSUMER_GROUP="processing-group"'
        Write-Host '$env:DATABASE_URL="postgresql://kokops:kokops_dev@localhost:5434/kokops"'
        Write-Host 'python -m uvicorn main:app --host 0.0.0.0 --port 8003 --reload'
        Write-Host ""
        Write-Host "========================================" -ForegroundColor Green
        Write-Host "  TERMINAL 3 - ML ENGINE (port 8004)" -ForegroundColor Green
        Write-Host "========================================" -ForegroundColor Green
        Write-Host "cd $MLEngineDir"
        Write-Host 'if (-not (Test-Path .venv)) { python -m venv .venv }'
        Write-Host '.\.venv\Scripts\Activate.ps1; pip install -q -r requirements.txt'
        Write-Host '$env:DATABASE_URL="postgresql://kokops:kokops_dev@localhost:5434/kokops"'
        Write-Host '$env:MLFLOW_TRACKING_URI="http://localhost:5000"'
        Write-Host 'python -m uvicorn main:app --host 0.0.0.0 --port 8004 --reload'
        Write-Host ""
        Write-Host "========================================" -ForegroundColor Cyan
        Write-Host "  TERMINAL 4 - FRONTEND (port 5173)" -ForegroundColor Cyan
        Write-Host "========================================" -ForegroundColor Cyan
        Write-Host "cd $ProjectRoot\src\frontend"
        Write-Host 'npm install; npm run dev'
        Write-Host ""
        Write-Host "NOTE: Copy each line separately!" -ForegroundColor Yellow
        Write-Host ""
    }
}
