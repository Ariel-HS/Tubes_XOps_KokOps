# Setup Superset Database Connection and Dashboards
# Run this after Superset is healthy

$ErrorActionPreference = "Stop"

Write-Host "=== Superset Setup Script ===" -ForegroundColor Cyan
Write-Host ""

# Check if Superset is running
$supersetHealth = curl.exe -s http://localhost:8088/health
if ($supersetHealth -ne "OK") {
    Write-Host "[ERROR] Superset is not running. Start it first with: docker compose up -d superset" -ForegroundColor Red
    exit 1
}
Write-Host "[OK] Superset is healthy" -ForegroundColor Green

# Login to get access token
Write-Host "[1/4] Logging in to Superset..." -ForegroundColor Yellow
$loginResponse = curl.exe -s -X POST http://localhost:8088/api/v1/security/login `
    -H "Content-Type: application/json" `
    -d '{"username": "admin", "password": "admin", "provider": "db", "refresh": true}'

$accessToken = ($loginResponse | ConvertFrom-Json).access_token
if (-not $accessToken) {
    Write-Host "[ERROR] Failed to login to Superset" -ForegroundColor Red
    Write-Host $loginResponse
    exit 1
}
Write-Host "[OK] Logged in successfully" -ForegroundColor Green

# Create database connection to PostgreSQL
Write-Host "[2/4] Creating PostgreSQL database connection..." -ForegroundColor Yellow

$dbPayload = @{
    database_name = "KokOps PostgreSQL"
    engine = "postgresql"
    configuration_method = "sqlalchemy_form"
    sqlalchemy_uri = "postgresql://kokops:kokops_dev@postgres:5432/kokops"
    expose_in_sqllab = $true
    allow_ctas = $true
    allow_cvas = $true
    allow_dml = $true
    allow_run_async = $true
    extra = '{"allows_virtual_table_explore": true}'
} | ConvertTo-Json

$dbResponse = curl.exe -s -X POST http://localhost:8088/api/v1/database/ `
    -H "Content-Type: application/json" `
    -H "Authorization: Bearer $accessToken" `
    -d $dbPayload

$dbResult = $dbResponse | ConvertFrom-Json -ErrorAction SilentlyContinue
if ($dbResult.id) {
    Write-Host "[OK] Database connection created (ID: $($dbResult.id))" -ForegroundColor Green
    $dbId = $dbResult.id
} elseif ($dbResponse -match "already exists") {
    Write-Host "[OK] Database connection already exists" -ForegroundColor Green
    # Get existing database ID
    $dbList = curl.exe -s http://localhost:8088/api/v1/database/ `
        -H "Authorization: Bearer $accessToken" | ConvertFrom-Json
    $dbId = ($dbList.result | Where-Object { $_.database_name -eq "KokOps PostgreSQL" }).id
} else {
    Write-Host "[WARN] Database response: $dbResponse" -ForegroundColor Yellow
    $dbId = 1  # Assume default
}

# Create dataset for ohlc_candles
Write-Host "[3/4] Creating datasets..." -ForegroundColor Yellow

# Dataset: OHLC Candles
$ohlcDataset = @{
    database = $dbId
    schema = "public"
    table_name = "ohlc_candles"
} | ConvertTo-Json

$ohlcResponse = curl.exe -s -X POST http://localhost:8088/api/v1/dataset/ `
    -H "Content-Type: application/json" `
    -H "Authorization: Bearer $accessToken" `
    -d $ohlcDataset

if ($ohlcResponse -match '"id"' -or $ohlcResponse -match "already exists") {
    Write-Host "  [OK] ohlc_candles dataset ready" -ForegroundColor Green
} else {
    Write-Host "  [WARN] ohlc_candles: $ohlcResponse" -ForegroundColor Yellow
}

# Dataset: Predictions
$predDataset = @{
    database = $dbId
    schema = "public"
    table_name = "predictions"
} | ConvertTo-Json

$predResponse = curl.exe -s -X POST http://localhost:8088/api/v1/dataset/ `
    -H "Content-Type: application/json" `
    -H "Authorization: Bearer $accessToken" `
    -d $predDataset

if ($predResponse -match '"id"' -or $predResponse -match "already exists") {
    Write-Host "  [OK] predictions dataset ready" -ForegroundColor Green
} else {
    Write-Host "  [WARN] predictions: $predResponse" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "[4/4] Setup Complete!" -ForegroundColor Green
Write-Host ""
Write-Host "=== Next Steps ===" -ForegroundColor Cyan
Write-Host "1. Open Superset: http://localhost:8088"
Write-Host "2. Login: admin / admin"
Write-Host "3. Go to SQL Lab > SQL Editor to query data"
Write-Host "4. Create Charts:"
Write-Host "   - Charts > + Chart"
Write-Host "   - Select dataset: ohlc_candles or predictions"
Write-Host "   - Choose chart type (Line, Bar, etc.)"
Write-Host ""
Write-Host "=== Sample SQL Queries ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "-- Latest OHLC Data" -ForegroundColor Gray
Write-Host "SELECT timestamp, open, high, low, close, volume"
Write-Host "FROM ohlc_candles"
Write-Host "WHERE product_id = 'BTC-USD'"
Write-Host "ORDER BY timestamp DESC"
Write-Host "LIMIT 100;"
Write-Host ""
Write-Host "-- Latest Predictions" -ForegroundColor Gray
Write-Host "SELECT timestamp, signal, confidence, price, sma_short, sma_long"
Write-Host "FROM predictions"
Write-Host "WHERE product_id = 'BTC-USD'"
Write-Host "ORDER BY timestamp DESC"
Write-Host "LIMIT 50;"
Write-Host ""
Write-Host "-- OHLC with Predictions (Join)" -ForegroundColor Gray
Write-Host "SELECT o.timestamp, o.open, o.high, o.low, o.close,"
Write-Host "       p.signal, p.confidence"
Write-Host "FROM ohlc_candles o"
Write-Host "LEFT JOIN predictions p ON o.timestamp = p.timestamp"
Write-Host "WHERE o.product_id = 'BTC-USD'"
Write-Host "ORDER BY o.timestamp DESC"
Write-Host "LIMIT 100;"
Write-Host ""
